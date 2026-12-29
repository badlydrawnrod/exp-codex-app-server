"""Git-backed checks for target and review-scope resolution."""

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from exp_codex_app_server.providers.github import GitHubProvider
from exp_codex_app_server.review_contract import (
    ReviewerRequest,
    ReviewRequest,
    ScopeRequest,
)
from exp_codex_app_server.scope_resolution import (
    PullRequest,
    ScopeResolutionError,
    resolve_request_target,
    resolve_scope,
    resolve_target,
    validate_scope_paths,
)


def git(directory: Path, *args: str) -> str:
    result = subprocess.run(
        ("git", "-C", str(directory), *args),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )
    return result.stdout.decode().strip()


def commit(directory: Path, message: str) -> str:
    git(directory, "add", "-A")
    git(directory, "-c", "user.name=Review Test", "-c", "user.email=review@example.test", "commit", "-m", message)
    return git(directory, "rev-parse", "HEAD")


@pytest.fixture
def repository(tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "checkout"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Review Test")
    git(repo, "config", "user.email", "review@example.test")
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("base\n")
    (repo / "docs").mkdir()
    (repo / "docs" / "guide.md").write_text("guide\n")
    base = commit(repo, "base")
    return repo, base


def test_target_resolves_relative_to_callers_cwd_and_dot(repository, tmp_path: Path) -> None:
    repo, _ = repository
    caller = tmp_path / "caller"
    caller.mkdir()
    relative = Path("../checkout")

    assert resolve_target(relative, cwd=caller) == repo.resolve()
    assert resolve_target(".", cwd=repo) == repo.resolve()
    request = ReviewRequest(
        target=str(relative),
        reviewers=(ReviewerRequest(reviewer="grug"),),
    )
    assert resolve_request_target(request, cwd=caller).target == str(repo.resolve())


def test_repository_and_path_only_scopes_keep_working_tree_context(repository) -> None:
    repo, _ = repository
    whole = resolve_scope(repo, ScopeRequest(kind="repository"))
    selected = resolve_scope(repo, ScopeRequest(kind="paths", paths=("src", "docs/guide.md")))

    assert whole.head.kind == "working_tree"
    assert whole.diff is None
    assert selected.request.paths == ("src", "docs/guide.md")
    assert selected.head.kind == "working_tree"


@pytest.mark.parametrize(
    "unsafe",
    ("/etc/passwd", "C:secret", "//server/share", "\\\\server\\share", "src\\app.py", "", "src//app.py", "./src", "src/../secret", "src/"),
)
def test_rejects_unsafe_or_ambiguous_path_values(repository, unsafe: str) -> None:
    repo, _ = repository
    with pytest.raises(ScopeResolutionError, match="Unsafe --path"):
        validate_scope_paths(repo, (unsafe,))


def test_rejects_symlink_that_resolves_outside_target(repository, tmp_path: Path) -> None:
    repo, _ = repository
    (repo / "outside").symlink_to(tmp_path, target_is_directory=True)

    with pytest.raises(ScopeResolutionError, match="outside the target"):
        validate_scope_paths(repo, ("outside/file.txt",))


def test_changes_include_staged_unstaged_and_untracked_with_path_narrowing(repository) -> None:
    repo, _ = repository
    (repo / "src" / "app.py").write_text("staged\n")
    git(repo, "add", "src/app.py")
    (repo / "src" / "app.py").write_text("staged and unstaged\n")
    (repo / "src" / "new file.py").write_text("untracked\n")
    (repo / "docs" / "new.md").write_text("outside selected path\n")

    result = resolve_scope(repo, ScopeRequest(kind="changes", paths=("src",)))

    assert "staged and unstaged" in result.diff
    assert "new file.py" in result.diff
    assert "outside selected path" not in result.diff
    assert result.head.kind == "working_tree"


def test_branch_excludes_local_changes_and_honors_base_override(repository) -> None:
    repo, base = repository
    git(repo, "checkout", "-b", "feature")
    (repo / "src" / "app.py").write_text("committed feature\n")
    head = commit(repo, "feature")
    (repo / "src" / "app.py").write_text("local uncommitted\n")

    result = resolve_scope(repo, ScopeRequest(kind="branch", base_ref=base))

    assert "committed feature" in result.diff
    assert "local uncommitted" not in result.diff
    assert result.head.revision == head
    assert result.head.kind == "git_revision"


def test_branch_changes_includes_committed_and_local_changes(repository) -> None:
    repo, base = repository
    git(repo, "checkout", "-b", "feature")
    (repo / "src" / "app.py").write_text("committed feature\n")
    commit(repo, "feature")
    (repo / "src" / "app.py").write_text("working feature\n")
    (repo / "src" / "local.py").write_text("new local file\n")

    result = resolve_scope(repo, ScopeRequest(kind="branch_changes", base_ref=base))

    assert "working feature" in result.diff
    assert "local.py" in result.diff
    assert result.head.kind == "working_tree"


def test_branch_changes_starts_at_merge_base_when_default_branch_advances(repository) -> None:
    repo, _ = repository
    git(repo, "checkout", "-b", "feature")
    (repo / "src" / "app.py").write_text("feature branch\n")
    commit(repo, "feature change")
    git(repo, "checkout", "main")
    (repo / "docs" / "guide.md").write_text("new default branch change\n")
    commit(repo, "advance default")
    git(repo, "checkout", "feature")
    (repo / "src" / "local.py").write_text("local file\n")

    result = resolve_scope(repo, ScopeRequest(kind="branch_changes", base_ref="main"))

    assert "feature branch" in result.diff
    assert "local.py" in result.diff
    assert "new default branch change" not in result.diff


def test_explicit_comparison_uses_selected_head_despite_working_tree_changes(repository) -> None:
    repo, base = repository
    git(repo, "checkout", "-b", "feature")
    (repo / "src" / "app.py").write_text("selected ref\n")
    head = commit(repo, "feature")
    (repo / "src" / "app.py").write_text("uncommitted noise\n")

    result = resolve_scope(
        repo,
        ScopeRequest(kind="comparison", base_ref=base, head_ref=head),
    )

    assert "selected ref" in result.diff
    assert "uncommitted noise" not in result.diff
    assert result.head.revision == head


class FakeGitHub:
    provider_id = "github"

    def __init__(self, default: str, pull: PullRequest) -> None:
        self.default = default
        self.pull = pull

    def default_branch(self, target: Path) -> str:
        return self.default

    def pull_request(self, target: Path, number: int) -> PullRequest:
        assert number == self.pull.number
        return self.pull

    def repository_identity(self, target: Path) -> str:
        return self.pull.repository


def test_default_branch_is_resolved_from_provider(repository) -> None:
    repo, base = repository
    git(repo, "checkout", "-b", "feature")
    (repo / "src" / "app.py").write_text("feature\n")
    commit(repo, "feature")
    provider = FakeGitHub("main", PullRequest("owner/repo", 7, base, base))

    result = resolve_scope(repo, ScopeRequest(kind="branch"), provider=provider)

    assert result.base.revision == base
    assert result.base.provider == "github"
    assert result.base.identity == "owner/repo"
    assert "feature" in result.diff


def test_github_adapter_resolves_metadata_from_origin_with_gh(repository, monkeypatch) -> None:
    repo, _ = repository
    git(repo, "remote", "add", "origin", "https://github.com/owner/repo.git")
    calls: list[tuple[str, ...]] = []
    responses = (
        b'{"default_branch":"main"}',
        b'{"base":{"sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"},'
        b'"head":{"sha":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}}',
    )
    real_run = subprocess.run

    def fake_run(args, **kwargs):
        if args[0] == "git":
            return real_run(args, **kwargs)
        calls.append(tuple(args))
        return subprocess.CompletedProcess(args, 0, responses[len(calls) - 1], b"")

    import exp_codex_app_server.providers.github as github_module

    monkeypatch.setattr(
        github_module,
        "subprocess",
        SimpleNamespace(run=fake_run, PIPE=subprocess.PIPE),
    )
    provider = GitHubProvider()

    assert provider.default_branch(repo) == "main"
    pull = provider.pull_request(repo, 42)

    assert pull == PullRequest(
        "owner/repo", 42, "a" * 40, "b" * 40
    )
    assert provider.repository_identity(repo) == "owner/repo"
    assert calls == [
        ("gh", "api", "repos/owner/repo"),
        ("gh", "api", "repos/owner/repo/pulls/42"),
    ]


def test_pull_request_records_provider_identity_and_selected_commits(repository) -> None:
    repo, base = repository
    git(repo, "checkout", "-b", "feature")
    (repo / "src" / "app.py").write_text("pull request change\n")
    head = commit(repo, "PR change")
    provider = FakeGitHub("main", PullRequest("owner/repo", 42, base, head))

    result = resolve_scope(repo, ScopeRequest(kind="pull_request", pull_request=42), provider=provider)

    assert result.diff and "pull request change" in result.diff
    assert result.base.provider == result.head.provider == "github"
    assert result.base.identity == result.head.identity == "owner/repo#42"
    assert result.base.revision == base
    assert result.head.revision == head


def test_fetches_missing_default_branch_and_pull_request_commits(repository, tmp_path) -> None:
    repo, base = repository
    remote = tmp_path / "remote.git"
    producer = tmp_path / "producer"
    git(repo, "clone", "--bare", str(repo), str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "clone", str(remote), str(producer))
    pr_checkout = tmp_path / "pr-checkout"
    git(repo, "clone", str(remote), str(pr_checkout))
    (producer / "src" / "app.py").write_text("remote change\n")
    head = commit(producer, "remote change")
    git(producer, "push", "origin", "HEAD:refs/heads/remote-only", "HEAD:refs/pull/42/head")

    provider = FakeGitHub("remote-only", PullRequest("owner/repo", 42, base, head))
    branch = resolve_scope(repo, ScopeRequest(kind="branch"), provider=provider)
    assert branch.base.revision == head

    # This separate checkout has not fetched the new commit.
    result = resolve_scope(pr_checkout, ScopeRequest(kind="pull_request", pull_request=42), provider=provider)
    assert result.head.revision == head
    assert "remote change" in result.diff


@pytest.mark.parametrize(
    "scope_request",
    (
        ScopeRequest(kind="comparison", base_ref="main"),
        ScopeRequest(kind="branch", head_ref="HEAD"),
        ScopeRequest(kind="changes", pull_request=3),
        ScopeRequest(kind="pull_request"),
        ScopeRequest(kind="paths"),
        ScopeRequest(kind="repository", paths=("src",)),
    ),
)
def test_rejects_conflicting_or_incomplete_scope_selectors(repository, scope_request) -> None:
    repo, _ = repository
    with pytest.raises(ScopeResolutionError):
        resolve_scope(repo, scope_request, provider=FakeGitHub("main", PullRequest("owner/repo", 3, "a", "b")))


def test_unresolved_ref_fails_closed_before_diff(repository) -> None:
    repo, _ = repository
    with pytest.raises(ScopeResolutionError, match="Cannot resolve Git ref"):
        resolve_scope(repo, ScopeRequest(kind="comparison", base_ref="missing", head_ref="HEAD"))


def test_default_branch_resolution_failure_suggests_explicit_base(repository) -> None:
    repo, _ = repository

    class UnavailableProvider(FakeGitHub):
        def default_branch(self, target: Path) -> str:
            raise ScopeResolutionError("metadata unavailable")

    provider = UnavailableProvider("main", PullRequest("owner/repo", 3, "a", "b"))
    with pytest.raises(ScopeResolutionError, match="choose --base REF"):
        resolve_scope(repo, ScopeRequest(kind="branch"), provider=provider)

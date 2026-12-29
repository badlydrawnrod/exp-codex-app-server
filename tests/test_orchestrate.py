"""Strategy execution and session accounting checks."""

import asyncio
from pathlib import Path

import pytest

from exp_codex_app_server.orchestrate import orchestrate_session, selected_head_context
from exp_codex_app_server.preflight import (
    preflight_review,
    unrestricted_reviewer,
    unrestricted_runner,
)
from exp_codex_app_server.review_contract import (
    Finding,
    ResolvedScope,
    ResolvedSource,
    ReviewerRequest,
    ReviewRequest,
    ReviewResult,
    ScopeRequest,
    StrategyRequest,
)
from exp_codex_app_server.review_operation import ReviewInterrupted, RunnerReviewRequest
from exp_codex_app_server.runners.definitions import CODEX_REVIEWER_DEFINITIONS


def success(summary: str = "Clean") -> ReviewResult:
    return ReviewResult(summary=summary, reviewer_summaries=[], findings=[])


def finding_result(reviewer: str) -> ReviewResult:
    return ReviewResult(
        summary="One observation",
        reviewer_summaries=[],
        findings=[Finding(
            title="Same issue",
            severity="low",
            description="A repeated observation.",
            recommendation="Review it.",
            reviewers=[reviewer],
            locations=[],
            evidence=None,
            impact=None,
            confidence=None,
        )],
    )


def request_for(
    root: Path,
    reviewers: tuple[ReviewerRequest, ...],
    *,
    strategies: tuple[StrategyRequest, ...] = (),
    scope: ScopeRequest | None = None,
) -> ReviewRequest:
    return ReviewRequest(
        target=str(root),
        reviewers=reviewers,
        strategies=strategies,
        scope=scope or ScopeRequest(kind="repository"),
    )


def resolved_for(request: ReviewRequest, *, revision: str | None = None, diff: str | None = None):
    head = (
        ResolvedSource(side="head", kind="git_revision", revision=revision)
        if revision
        else ResolvedSource(side="head", kind="working_tree")
    )
    return ResolvedScope(request=request.scope, head=head, diff=diff)


def plan_for(
    request: ReviewRequest,
    resolved: ResolvedScope,
    *,
    reviewers=None,
    runners=None,
    default_runner="codex",
    applicability=lambda *_: None,
):
    return preflight_review(
        request,
        resolved,
        reviewers=reviewers or CODEX_REVIEWER_DEFINITIONS,
        runners=runners or {"codex": unrestricted_runner("codex", frozenset(CODEX_REVIEWER_DEFINITIONS))},
        default_runner=default_runner,
        applicability=applicability,
    )


def run(coro):
    return asyncio.run(coro)


def deterministic_ids():
    values = iter(f"context-{number}" for number in range(1, 20))
    return lambda: next(values)


def git(repo: Path, *args: str) -> str:
    import subprocess

    result = subprocess.run(
        ("git", "-C", str(repo), *args),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return result.stdout.strip()


def test_independent_runs_use_separate_contexts_and_keep_request_order(tmp_path: Path) -> None:
    request = request_for(
        tmp_path,
        (ReviewerRequest(reviewer="grug"), ReviewerRequest(reviewer="skeptic")),
    )
    resolved = resolved_for(request)
    plan = plan_for(request, resolved)
    calls: list[tuple[str, str]] = []
    completion_order: list[str] = []

    async def runner(run_request: RunnerReviewRequest, _activity):
        reviewer = run_request.reviewers[0]
        calls.append((reviewer, run_request.context_id))
        if reviewer == "grug":
            await asyncio.sleep(0.03)
            completion_order.append(reviewer)
            raise RuntimeError("first independent run failed")
        completion_order.append(reviewer)
        return success(reviewer)

    session = run(orchestrate_session(
        request,
        resolved,
        plan,
        runners={"codex": runner},
        context_id_factory=deterministic_ids(),
    ))

    assert {reviewer: context for reviewer, context in calls} == {
        "grug": "context-1",
        "skeptic": "context-2",
    }
    assert completion_order == ["skeptic", "grug"]
    assert [outcome.reviewers for outcome in session.runs] == [("grug",), ("skeptic",)]
    assert [item.status for item in session.coverage] == ["failed", "succeeded"]
    assert session.status == "partial"


def test_progress_events_keep_activity_scoped_to_concurrent_runs(tmp_path: Path) -> None:
    request = request_for(
        tmp_path,
        (ReviewerRequest(reviewer="grug"), ReviewerRequest(reviewer="skeptic")),
        strategies=(StrategyRequest(runner="codex", strategy="independent"),),
    )
    resolved = resolved_for(request)
    plan = plan_for(request, resolved)
    events = []
    activity_messages = []

    async def runner(run_request: RunnerReviewRequest, activity):
        reviewer = run_request.reviewers[0]
        await activity(f"inspecting {reviewer}")
        await asyncio.sleep(0)
        return success()

    async def on_activity(message: str) -> None:
        activity_messages.append(message)

    session = run(orchestrate_session(
        request,
        resolved,
        plan,
        runners={"codex": runner},
        on_activity=on_activity,
        on_progress=events.append,
    ))

    assert session.status == "completed"
    assert set(activity_messages) == {"inspecting grug", "inspecting skeptic"}
    states_by_reviewer = {
        reviewer: [event.state for event in events if event.reviewers == (reviewer,)]
        for reviewer in ("grug", "skeptic")
    }
    assert states_by_reviewer == {
        "grug": ["started", "activity", "completed"],
        "skeptic": ["started", "activity", "completed"],
    }


def test_invalid_runner_attribution_becomes_failed_run_and_peer_continues(tmp_path: Path) -> None:
    request = request_for(
        tmp_path,
        (ReviewerRequest(reviewer="grug"), ReviewerRequest(reviewer="skeptic")),
    )
    resolved = resolved_for(request)
    plan = plan_for(request, resolved)

    async def runner(run_request: RunnerReviewRequest, _activity):
        if run_request.reviewers == ("grug",):
            return finding_result("intruder")
        return success("Skeptic completed")

    session = run(orchestrate_session(
        request,
        resolved,
        plan,
        runners={"codex": runner},
        context_id_factory=deterministic_ids(),
    ))

    assert [outcome.status for outcome in session.runs] == ["failed", "completed"]
    assert [coverage.status for coverage in session.coverage] == ["failed", "succeeded"]
    assert "outside the run" in session.runs[0].error


def test_sequential_skips_not_applicable_reviewers_and_shares_context_when_supported(tmp_path: Path) -> None:
    request = request_for(
        tmp_path,
        tuple(ReviewerRequest(reviewer=name) for name in ("grug", "skeptic", "nasreddin")),
        strategies=(StrategyRequest(runner="codex", strategy="sequential"),),
        scope=ScopeRequest(kind="changes"),
    )
    resolved = resolved_for(request, diff="diff")
    runner_definition = unrestricted_runner(
        "codex", frozenset(CODEX_REVIEWER_DEFINITIONS), supports_shared_context=True
    )
    plan = plan_for(
        request,
        resolved,
        runners={"codex": runner_definition},
        applicability=lambda reviewer, _scope: "No matching input" if reviewer.id == "skeptic" else None,
    )
    calls: list[tuple[str, str]] = []

    async def runner(run_request: RunnerReviewRequest, _activity):
        calls.append((run_request.reviewers[0], run_request.context_id))
        return success()

    session = run(orchestrate_session(
        request, resolved, plan, runners={"codex": runner}, context_id_factory=deterministic_ids()
    ))

    assert [name for name, _ in calls] == ["grug", "nasreddin"]
    assert calls[0][1] == calls[1][1] == "context-1"
    assert [item.status for item in session.coverage] == ["succeeded", "not_applicable", "succeeded"]
    assert session.status == "completed"


def test_sequential_stops_after_failure_and_marks_later_reviewers_not_attempted(tmp_path: Path) -> None:
    request = request_for(
        tmp_path,
        tuple(ReviewerRequest(reviewer=name) for name in ("grug", "skeptic", "nasreddin")),
        strategies=(StrategyRequest(runner="codex", strategy="sequential"),),
    )
    resolved = resolved_for(request)
    plan = plan_for(request, resolved)
    calls: list[str] = []

    async def runner(run_request: RunnerReviewRequest, _activity):
        reviewer = run_request.reviewers[0]
        calls.append(reviewer)
        if reviewer == "skeptic":
            raise RuntimeError("runner failed")
        return success(reviewer)

    session = run(orchestrate_session(
        request, resolved, plan, runners={"codex": runner}, context_id_factory=deterministic_ids()
    ))

    assert calls == ["grug", "skeptic"]
    assert [item.status for item in session.coverage] == ["succeeded", "failed", "not_attempted"]
    assert session.coverage[2].reason == "Earlier sequential run failed"
    assert session.status == "partial"


def test_joint_run_includes_only_applicable_reviewers_and_preserves_attribution(tmp_path: Path) -> None:
    request = request_for(
        tmp_path,
        tuple(ReviewerRequest(reviewer=name) for name in ("grug", "skeptic", "nasreddin")),
        strategies=(StrategyRequest(runner="codex", strategy="joint"),),
        scope=ScopeRequest(kind="changes"),
    )
    resolved = resolved_for(request, diff="diff")
    plan = plan_for(
        request,
        resolved,
        applicability=lambda reviewer, _scope: "No matching input" if reviewer.id == "skeptic" else None,
    )
    calls: list[tuple[str, ...]] = []

    async def runner(run_request: RunnerReviewRequest, _activity):
        calls.append(run_request.reviewers)
        return finding_result("grug")

    session = run(orchestrate_session(request, resolved, plan, runners={"codex": runner}))

    assert calls == [("grug", "nasreddin")]
    assert len(session.runs) == 1
    assert session.runs[0].reviewers == ("grug", "nasreddin")
    assert session.runs[0].result.findings[0].reviewers == ["grug"]
    assert [item.status for item in session.coverage] == ["succeeded", "not_applicable", "succeeded"]


def test_all_not_applicable_joint_group_starts_no_runner_and_completes(tmp_path: Path) -> None:
    request = request_for(
        tmp_path,
        (ReviewerRequest(reviewer="grug"),),
        strategies=(StrategyRequest(runner="codex", strategy="joint"),),
        scope=ScopeRequest(kind="changes"),
    )
    resolved = resolved_for(request, diff="")
    plan = plan_for(request, resolved, applicability=lambda *_: "Empty diff")
    session = run(orchestrate_session(request, resolved, plan, runners={}))

    assert session.runs == ()
    assert session.coverage[0].status == "not_applicable"
    assert session.status == "completed"


def test_sequential_runner_without_shared_context_gets_separate_contexts(tmp_path: Path) -> None:
    request = request_for(
        tmp_path,
        (ReviewerRequest(reviewer="grug"), ReviewerRequest(reviewer="skeptic")),
        strategies=(StrategyRequest(runner="codex", strategy="sequential"),),
    )
    resolved = resolved_for(request)
    plan = plan_for(request, resolved)
    contexts: list[str] = []

    async def runner(run_request: RunnerReviewRequest, _activity):
        contexts.append(run_request.context_id)
        return success()

    session = run(orchestrate_session(
        request, resolved, plan, runners={"codex": runner}, context_id_factory=deterministic_ids()
    ))
    assert contexts == ["context-1", "context-2"]
    assert session.status == "completed"


def test_failure_in_one_runner_group_does_not_prevent_another_group(tmp_path: Path) -> None:
    request = request_for(
        tmp_path,
        (ReviewerRequest(reviewer="grug", runner="first"), ReviewerRequest(reviewer="skeptic", runner="second")),
        strategies=(
            StrategyRequest(runner="first", strategy="independent"),
            StrategyRequest(runner="second", strategy="independent"),
        ),
    )
    resolved = resolved_for(request)
    reviewer_defs = {
        name: unrestricted_reviewer(name, frozenset({runner}))
        for name, runner in (("grug", "first"), ("skeptic", "second"))
    }
    runner_defs = {
        runner: unrestricted_runner(runner, frozenset({reviewer}))
        for reviewer, runner in (("grug", "first"), ("skeptic", "second"))
    }
    plan = plan_for(request, resolved, reviewers=reviewer_defs, runners=runner_defs, default_runner=None)
    calls: list[str] = []

    async def fails(run_request: RunnerReviewRequest, _activity):
        calls.append(run_request.reviewers[0])
        raise RuntimeError("first runner failed")

    async def succeeds(run_request: RunnerReviewRequest, _activity):
        calls.append(run_request.reviewers[0])
        return success()

    session = run(orchestrate_session(
        request, resolved, plan, runners={"first": fails, "second": succeeds}
    ))

    assert calls == ["grug", "skeptic"]
    assert [item.status for item in session.coverage] == ["failed", "succeeded"]
    assert session.status == "partial"


def test_similar_findings_stay_in_separate_runs_and_empty_success_is_success(tmp_path: Path) -> None:
    request = request_for(
        tmp_path,
        tuple(
            ReviewerRequest(reviewer=name)
            for name in ("grug", "skeptic", "nasreddin")
        ),
    )
    resolved = resolved_for(request)
    plan = plan_for(request, resolved)

    async def runner(run_request: RunnerReviewRequest, _activity):
        reviewer = run_request.reviewers[0]
        return success() if reviewer == "grug" else finding_result(reviewer)

    session = run(orchestrate_session(request, resolved, plan, runners={"codex": runner}))
    assert session.runs[0].result.findings == []
    assert session.runs[1].result.findings[0].reviewers == ["skeptic"]
    assert session.runs[2].result.findings[0].reviewers == ["nasreddin"]
    assert session.runs[1].result.findings[0].title == session.runs[2].result.findings[0].title
    assert [len(outcome.result.findings) for outcome in session.runs] == [0, 1, 1]
    assert session.status == "completed"


def test_runner_interruption_is_not_saved_as_a_failed_session(tmp_path: Path) -> None:
    request = request_for(tmp_path, (ReviewerRequest(reviewer="grug"),))
    resolved = resolved_for(request)
    plan = plan_for(request, resolved)

    async def runner(_request: RunnerReviewRequest, _activity):
        raise ReviewInterrupted("interrupted")

    with pytest.raises(ReviewInterrupted):
        run(orchestrate_session(request, resolved, plan, runners={"codex": runner}))


def test_selected_commit_context_uses_detached_worktree_and_cleans_it(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Review Test")
    git(repo, "config", "user.email", "review@example.test")
    (repo / "version.txt").write_text("selected\n")
    git(repo, "add", "version.txt")
    git(repo, "commit", "-m", "selected")
    revision = git(repo, "rev-parse", "HEAD")
    (repo / "version.txt").write_text("working tree\n")
    scope = ResolvedScope(
        request=ScopeRequest(kind="comparison", base_ref="HEAD~1", head_ref=revision),
        head=ResolvedSource(side="head", kind="git_revision", revision=revision),
        diff="selected diff",
    )

    with selected_head_context(repo, scope) as context:
        assert context != repo
        assert (context / "version.txt").read_text() == "selected\n"
        assert git(repo, "branch", "--show-current") == "main"
        assert (repo / "version.txt").read_text() == "working tree\n"

    assert not context.exists()
    assert git(repo, "worktree", "list", "--porcelain").count("worktree ") == 1


def test_committed_review_runner_receives_selected_head_context_and_diff(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Review Test")
    git(repo, "config", "user.email", "review@example.test")
    (repo / "version.txt").write_text("base\n")
    git(repo, "add", "version.txt")
    git(repo, "commit", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    (repo / "version.txt").write_text("selected\n")
    git(repo, "add", "version.txt")
    git(repo, "commit", "-m", "selected")
    head = git(repo, "rev-parse", "HEAD")
    (repo / "version.txt").write_text("working tree stays intact\n")

    request = request_for(
        repo,
        (ReviewerRequest(reviewer="grug"),),
        scope=ScopeRequest(kind="comparison", base_ref=base, head_ref=head),
    )
    resolved = ResolvedScope(
        request=request.scope,
        base=ResolvedSource(side="base", kind="git_revision", revision=base),
        head=ResolvedSource(side="head", kind="git_revision", revision=head),
        diff="selected patch",
    )
    plan = plan_for(request, resolved)
    observed: list[tuple[str, str, str]] = []

    async def runner(run_request: RunnerReviewRequest, _activity):
        observed.append((
            (run_request.repo_path / "version.txt").read_text(),
            run_request.resolved_scope.diff,
            run_request.context_id,
        ))
        return success()

    session = run(orchestrate_session(request, resolved, plan, runners={"codex": runner}))

    assert observed == [("selected\n", "selected patch", session.runs[0].context_id)]
    assert git(repo, "branch", "--show-current") == "main"
    assert (repo / "version.txt").read_text() == "working tree stays intact\n"
    assert git(repo, "worktree", "list", "--porcelain").count("worktree ") == 1

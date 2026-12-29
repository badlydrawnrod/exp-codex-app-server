import json
import subprocess
from pathlib import Path

from exp_codex_app_server import cli
from exp_codex_app_server.preflight import (
    preflight_review,
    unrestricted_reviewer,
    unrestricted_runner,
)
from exp_codex_app_server.review_contract import (
    Finding,
    ReviewResult,
    SourceLocation,
)


def _git(target: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(target), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _repository(path: Path) -> Path:
    path.mkdir()
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    _git(path, "config", "user.email", "review@example.test")
    _git(path, "config", "user.name", "Review Test")
    (path / "src").mkdir()
    (path / "src" / "module.py").write_text("before = True\n")
    _git(path, "add", "src/module.py")
    _git(path, "commit", "-qm", "initial")
    return path


def test_cli_changes_scope_runs_fake_reviewer_and_captures_source(
    tmp_path, monkeypatch, capsys
):
    target = _repository(tmp_path / "target")
    source = target / "src" / "module.py"
    source.write_text("after = True\n")
    received = []

    async def runner(request, _on_activity):
        received.append(request)
        assert request.resolved_scope.request.kind == "changes"
        assert "+after = True" in request.resolved_scope.diff
        return ReviewResult(
            summary="One scoped finding",
            reviewer_summaries=[],
            findings=[
                Finding(
                    title="Check the changed value",
                    severity="medium",
                    description="The value needs review.",
                    recommendation="Check its use.",
                    reviewers=["grug"],
                    locations=[
                        SourceLocation(
                            path="src/module.py",
                            side="head",
                            start_line=1,
                            end_line=1,
                        )
                    ],
                    evidence=None,
                    impact=None,
                    confidence=None,
                )
            ],
        )

    monkeypatch.setattr(cli, "_runner_implementations", lambda: {"codex": runner})
    status = cli.main(["run", str(target), "--reviewer", "grug", "--changes"])
    captured = capsys.readouterr()
    assert status == 0
    assert captured.err == (
        "review: starting review (1 run planned)\n"
        "review: grug completed (0s)\n"
    )
    assert len(received) == 1
    assert received[0].repo_path == target
    artifact = json.loads(captured.out)
    assert artifact["request"]["scope"]["kind"] == "changes"
    location = artifact["runs"][0]["result"]["findings"][0]["locations"][0]
    assert location["context"]["status"] == "captured"
    assert location["context"]["excerpt"] == "after = True"
    assert location["context"]["matches_reviewed_bytes"] == "unknown"


def test_cli_all_not_applicable_session_completes_without_loading_runner(
    tmp_path, monkeypatch, capsys
):
    target = _repository(tmp_path / "target")
    reviewer_definitions = {
        "grug": unrestricted_reviewer("grug", frozenset({"codex"}))
    }
    runner_definitions = {
        "codex": unrestricted_runner("codex", frozenset({"grug"}))
    }

    def preflight_with_no_matching_input(*args, **kwargs):
        return preflight_review(
            *args,
            **kwargs,
            applicability=lambda _definition, _scope: "No matching input",
        )

    monkeypatch.setattr(
        cli,
        "_catalogs",
        lambda: (
            preflight_with_no_matching_input,
            reviewer_definitions,
            runner_definitions,
            "codex",
            {},
        ),
    )

    def unexpected_runner_load():
        raise AssertionError("An all-not-applicable request must not load a runner")

    monkeypatch.setattr(cli, "_runner_implementations", unexpected_runner_load)
    status = cli.main(["run", str(target), "--reviewer", "grug"])
    captured = capsys.readouterr()
    assert status == 0
    assert captured.err == ""
    artifact = json.loads(captured.out)
    assert artifact["status"] == "completed"
    assert artifact["coverage"][0]["status"] == "not_applicable"

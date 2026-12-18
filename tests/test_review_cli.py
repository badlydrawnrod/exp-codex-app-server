import io
import subprocess
from types import SimpleNamespace
from pathlib import Path

import pytest

from exp_codex_app_server import cli
from exp_codex_app_server.review_contract import ReviewResult


@pytest.mark.parametrize(("flags", "kind", "base"), [
    (["--changes"], "changes", None),
    (["--branch"], "branch", None),
    (["--branch", "--base", "main"], "branch", "main"),
    (["--branch", "--changes", "--base", "main"], "branch_changes", "main"),
])
def test_scope_selectors(flags, kind, base):
    args = cli._parser().parse_args(["run", ".", "--reviewer", "grug", *flags])
    scope = cli._scope(args)
    assert scope.kind == kind
    assert scope.base_ref == base


@pytest.mark.parametrize("flags", [
    ["--branch", "--head", "HEAD"],
    ["--changes", "--base", "main"],
    ["--branch", "--pr", "1"],
])
def test_conflicting_scope_selectors_are_rejected(flags):
    args = cli._parser().parse_args(["run", ".", "--reviewer", "grug", *flags])
    with pytest.raises(ValueError):
        cli._scope(args)


def _repository(path: Path) -> Path:
    path.mkdir()
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.email", "review@example.test"], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.name", "Review Test"], check=True)
    (path / "README.md").write_text("review target\n")
    subprocess.run(["git", "-C", str(path), "add", "README.md"], check=True)
    subprocess.run(["git", "-C", str(path), "commit", "-qm", "initial"], check=True)
    return path


def test_run_writes_only_selected_report_and_progress_to_stderr(tmp_path, monkeypatch, capsys):
    target = _repository(tmp_path / "target")
    async def runner(request, on_activity):
        await on_activity("review started")
        return ReviewResult(summary="No findings", reviewer_summaries=[], findings=[])

    monkeypatch.setattr(cli, "_runner_implementations", lambda: {"codex": runner})
    status = cli.main(["run", str(target), "--reviewer", "grug", "--format", "markdown"])
    captured = capsys.readouterr()
    assert status == 0
    assert captured.out.startswith("# Review session · completed\n")
    assert "review started" not in captured.out
    assert captured.err == "review started\n"


def test_failed_run_emits_artifact_and_returns_one(tmp_path, monkeypatch, capsys):
    target = _repository(tmp_path / "target")

    async def runner(_request, _on_activity):
        raise RuntimeError("reviewer failed")

    monkeypatch.setattr(cli, "_runner_implementations", lambda: {"codex": runner})
    status = cli.main(["run", str(target), "--reviewer", "grug"])
    captured = capsys.readouterr()
    assert status == 1
    assert '"status": "failed"' in captured.out
    assert "reviewer failed" in captured.out
    assert captured.err == ""


def test_partial_run_emits_session_and_returns_one(tmp_path, monkeypatch, capsys):
    target = _repository(tmp_path / "target")

    async def runner(request, _on_activity):
        if request.reviewers == ("grug",):
            return ReviewResult(summary="Completed", reviewer_summaries=[], findings=[])
        raise RuntimeError("second reviewer failed")

    monkeypatch.setattr(cli, "_runner_implementations", lambda: {"codex": runner})
    status = cli.main([
        "run", str(target), "--reviewer", "grug", "--reviewer", "skeptic",
        "--strategy", "codex:independent",
    ])
    captured = capsys.readouterr()
    assert status == 1
    assert '"status": "partial"' in captured.out
    assert "second reviewer failed" in captured.out
    assert captured.err == ""


def test_invalid_invocation_has_diagnostic_and_no_result(tmp_path, capsys):
    status = cli.main(["run", str(tmp_path), "--reviewer", "grug", "--severity", "high"])
    captured = capsys.readouterr()
    assert status != 0
    assert captured.out == ""
    assert "cannot be used with JSON" in captured.err


def test_render_partial_artifact_from_file_succeeds(tmp_path, monkeypatch, capsys):
    target = _repository(tmp_path / "target")
    async def runner(_request, _on_activity):
        raise RuntimeError("reviewer failed")

    monkeypatch.setattr(cli, "_runner_implementations", lambda: {"codex": runner})
    assert cli.main(["run", str(target), "--reviewer", "grug"]) == 1
    artifact = tmp_path / "session.json"
    artifact.write_text(capsys.readouterr().out)
    status = cli.main(["render", str(artifact), "--format", "markdown"])
    rendered = capsys.readouterr()
    assert status == 0
    assert "Review session · failed" in rendered.out
    assert "reviewer failed" in rendered.out
    assert rendered.err == ""


def test_direct_and_offline_reports_match_and_render_reads_stdin(tmp_path, monkeypatch, capsys):
    target = _repository(tmp_path / "target")

    async def runner(_request, _on_activity):
        return ReviewResult(summary="No findings", reviewer_summaries=[], findings=[])

    monkeypatch.setattr(cli, "_runner_implementations", lambda: {"codex": runner})
    assert cli.main(["run", str(target), "--reviewer", "grug", "--format", "markdown"]) == 0
    direct = capsys.readouterr().out
    assert cli.main(["run", str(target), "--reviewer", "grug"]) == 0
    artifact = capsys.readouterr().out
    monkeypatch.setattr(
        cli.sys, "stdin", SimpleNamespace(buffer=io.BytesIO(artifact.encode()))
    )
    assert cli.main(["render", "-", "--format", "markdown"]) == 0
    offline = capsys.readouterr()
    assert offline.out == direct
    assert offline.err == ""


def test_invalid_artifact_emits_no_report(tmp_path, capsys):
    artifact = tmp_path / "bad.json"
    artifact.write_text("not json")
    status = cli.main(["render", str(artifact), "--format", "html"])
    captured = capsys.readouterr()
    assert status != 0
    assert captured.out == ""
    assert "Invalid review JSON" in captured.err


def test_interrupt_returns_130_without_output(monkeypatch, capsys):
    def interrupt(awaitable):
        awaitable.close()
        raise KeyboardInterrupt

    monkeypatch.setattr(cli.asyncio, "run", interrupt)
    status = cli.main(["run", ".", "--reviewer", "grug"])
    captured = capsys.readouterr()
    assert status == 130
    assert captured.out == ""
    assert captured.err == ""


def test_core_and_render_imports_do_not_load_codex_or_web_modules():
    result = subprocess.run(
        [
            "python",
            "-c",
            "import sys; import exp_codex_app_server.cli; "
            "assert 'openai_codex' not in sys.modules; "
            "assert 'fastapi' not in sys.modules; assert 'uvicorn' not in sys.modules",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr

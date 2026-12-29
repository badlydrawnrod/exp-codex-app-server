import io
import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from exp_codex_app_server import cli
from exp_codex_app_server.preflight import unrestricted_reviewer, unrestricted_runner
from exp_codex_app_server.review_contract import Finding, ReviewResult, SourceLocation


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
    assert captured.err.startswith("review: starting review (1 run planned)\n")
    assert "review: grug completed (" in captured.err
    assert "review started" not in captured.err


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
    assert captured.err == (
        "review: starting review (1 run planned)\n"
        "review: grug failed (0s)\n"
    )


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
    assert captured.err == (
        "review: starting review (2 runs planned)\n"
        "review: grug completed (0s)\n"
        "review: skeptic failed (0s)\n"
    )


@pytest.mark.parametrize("format_flags", [[], ["--format", "json"]])
def test_severity_with_json_suggests_report_formats(tmp_path, monkeypatch, capsys, format_flags):
    monkeypatch.setattr(cli, "_run", lambda _: pytest.fail("invalid options reached run"))
    status = cli.main([
        "run", str(tmp_path), "--reviewer", "grug", "--severity", "high", *format_flags,
    ])
    captured = capsys.readouterr()
    assert status == 2
    assert captured.out == ""
    assert "cannot be used with JSON" in captured.err
    assert "--format markdown or --format html" in captured.err


def test_unknown_reviewer_points_to_discovery(tmp_path, monkeypatch, capsys):
    target = _repository(tmp_path / "target")
    monkeypatch.setattr(cli, "_runner_implementations", lambda: pytest.fail("runner loaded"))

    status = cli.main(["run", str(target), "--reviewer", "typo"])
    captured = capsys.readouterr()

    assert status == 2
    assert captured.out == ""
    assert "Unknown reviewer: typo" in captured.err
    assert "review reviewers" in captured.err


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


def test_stdin_render_matches_direct_report_after_checkout_removal(tmp_path, monkeypatch, capsys):
    target = _repository(tmp_path / "target")
    (target / "source.py").write_text("def fragile():\n    return None\n")

    async def runner(_request, _on_activity):
        return ReviewResult(
            summary="One finding",
            reviewer_summaries=[],
            findings=[
                Finding(
                    title="Handle the missing value",
                    severity="high",
                    description="The return value is not handled.",
                    recommendation="Handle the missing value at the call site.",
                    reviewers=["grug"],
                    locations=[SourceLocation(path="source.py", side="head", start_line=2, end_line=2)],
                    evidence=None,
                    impact=None,
                    confidence=None,
                )
            ],
        )

    monkeypatch.setattr(cli, "_runner_implementations", lambda: {"codex": runner})
    assert cli.main(["run", str(target), "--reviewer", "grug", "--format", "markdown"]) == 0
    direct = capsys.readouterr().out
    assert cli.main(["run", str(target), "--reviewer", "grug"]) == 0
    artifact = capsys.readouterr().out

    shutil.rmtree(target)
    monkeypatch.setattr(
        cli, "_runner_implementations", lambda: pytest.fail("offline render loaded a runner")
    )
    monkeypatch.setattr(
        cli.sys, "stdin", SimpleNamespace(buffer=io.BytesIO(artifact.encode()))
    )
    assert cli.main(["render", "-", "--format", "markdown"]) == 0
    offline = capsys.readouterr()
    assert offline.out == direct
    assert "return None" in offline.out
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


def test_reviewers_lists_registered_definitions_outside_a_repository(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        cli,
        "_runner_implementations",
        lambda: pytest.fail("discovery started a runner"),
    )

    status = cli.main(["reviewers"])
    captured = capsys.readouterr()

    assert status == 0
    assert "Available reviewers (all run with codex)" in captured.out
    assert "[runners:" not in captured.out
    assert "grug" in captured.out
    assert "Spot overengineering and maintenance risks" in captured.out
    assert "Use a reviewer ID: review run . --reviewer grug --format markdown" in captured.out
    assert captured.err == ""


def test_reviewer_json_is_versioned_and_stably_sorted(capsys):
    status = cli.main(["reviewers", "--format", "json"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert status == 0
    assert payload["version"] == 1
    assert [item["id"] for item in payload["reviewers"]] == sorted(
        item["id"] for item in payload["reviewers"]
    )
    grug = next(item for item in payload["reviewers"] if item["id"] == "grug")
    assert grug["description"] == (
        "Review the requested scope for unnecessary complexity, overengineering, "
        "and maintainability risks. Use when asked for a Grug review."
    )
    assert set(grug) == {
        "id",
        "description",
        "compatible_runners",
        "required_runner",
        "scope_kinds",
        "input_kinds",
    }
    assert captured.err == ""


def test_reviewer_filter_returns_only_compatible_entries_and_empty_succeeds(
    monkeypatch, capsys
):
    assert cli.main(["reviewers", "--runner", "codex"]) == 0
    filtered = capsys.readouterr()
    assert "Spot overengineering and maintenance risks" in filtered.out
    assert filtered.err == ""

    monkeypatch.setattr(
        cli,
        "_discovery_catalogs",
        lambda: ({}, {"codex": unrestricted_runner("codex", frozenset())}, {}),
    )
    assert cli.main(["reviewers", "--runner", "codex"]) == 0
    empty = capsys.readouterr()
    assert empty.out == "No reviewers registered.\n"
    assert empty.err == ""


def test_reviewer_is_listed_once_with_all_runners_and_required_runner(monkeypatch, capsys):
    reviewer = unrestricted_reviewer(
        "grug", frozenset({"codex", "other"}), required_runner="codex"
    )
    runners = {
        "other": unrestricted_runner("other", frozenset({"grug"})),
        "codex": unrestricted_runner("codex", frozenset({"grug"})),
    }
    monkeypatch.setattr(cli, "_discovery_catalogs", lambda: ({"grug": reviewer}, runners, {}))

    assert cli.main(["reviewers", "--format", "json"]) == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert len(payload["reviewers"]) == 1
    assert payload["reviewers"][0]["compatible_runners"] == ["codex", "other"]
    assert payload["reviewers"][0]["required_runner"] == "codex"
    assert captured.err == ""

    assert cli.main(["reviewers"]) == 0
    text = capsys.readouterr()
    assert "Available reviewers (shared runners: codex, other)" in text.out
    assert "[runners:" not in text.out
    assert "Review using grug. [requires: codex]" in text.out
    assert text.err == ""


def test_unknown_runner_and_format_fail_without_discovery_output(capsys):
    assert cli.main(["reviewers", "--runner", "missing"]) == 2
    unknown_runner = capsys.readouterr()
    assert unknown_runner.out == ""
    assert "Unknown runner: missing" in unknown_runner.err

    with pytest.raises(SystemExit) as exc_info:
        cli.main(["reviewers", "--format", "yaml"])
    unsupported = capsys.readouterr()
    assert exc_info.value.code == 2
    assert unsupported.out == ""
    assert "invalid choice" in unsupported.err


def test_runner_list_and_detail_json_have_documented_shapes(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        cli,
        "_runner_implementations",
        lambda: pytest.fail("discovery started a runner"),
    )
    assert cli.main(["runners", "--format", "json"]) == 0
    listing = capsys.readouterr()
    list_payload = json.loads(listing.out)
    assert list_payload["version"] == 1
    assert list_payload["runners"] == [
        {
            "id": "codex",
            "description": "Run bundled reviewers with the OpenAI Codex app server.",
        }
    ]
    assert listing.err == ""

    assert cli.main(["runners", "show", "codex", "--format", "json"]) == 0
    detail = capsys.readouterr()
    detail_payload = json.loads(detail.out)
    assert detail_payload["version"] == 1
    runner = detail_payload["runner"]
    assert runner["id"] == "codex"
    assert runner["reviewers"] == sorted(runner["reviewers"])
    assert runner["scope_kinds"] == sorted(runner["scope_kinds"])
    assert runner["input_kinds"] == sorted(runner["input_kinds"])
    assert runner["strategies"] == sorted(runner["strategies"])
    options = {item["name"]: item for item in runner["options"]}
    assert options["effort"]["choices"] == ["high", "low", "medium", "minimal", "xhigh"]
    assert options["effort"]["default"] == "high"
    assert options["model"]["default"] == "gpt-6-luna"
    assert options["guidance"]["repeatable"] is True
    assert detail.err == ""


def test_runner_detail_text_names_absent_default_strategy(monkeypatch, capsys):
    runner = unrestricted_runner(
        "fixture", frozenset(), default_strategy=None, description="Fixture runner."
    )
    monkeypatch.setattr(cli, "_discovery_catalogs", lambda: ({}, {"fixture": runner}, {}))

    assert cli.main(["runners", "show", "fixture"]) == 0
    captured = capsys.readouterr()
    assert "Default strategy: (none)" in captured.out
    assert "Use --option [RUNNER:]NAME=VALUE." in captured.out
    assert "Options\n-------\n" in captured.out
    assert "  (none)" in captured.out
    assert captured.err == ""


def test_runner_detail_text_separates_and_wraps_option_metadata(capsys):
    assert cli.main(["runners", "show", "codex"]) == 0
    output = capsys.readouterr().out
    assert "Options\n-------" in output
    assert "  effort (string; one of: high, low, medium, minimal, xhigh; default: high; repeatable: no)" in output
    assert "    Reasoning effort for the Codex review; accepted levels depend on the model." in output
    assert "  model (string; A non-empty string.; default: gpt-6-luna; repeatable: no)" in output


def test_unknown_runner_detail_has_no_stdout(capsys):
    assert cli.main(["runners", "show", "missing"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Unknown runner: missing" in captured.err


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        (["--help"], ("review reviewers", "review run . --reviewer grug --format markdown")),
        (["run", "--help"], (
            "whole target checkout", "default: json", "runner settings",
            "review reviewers", "review runners show codex", "exact severity",
        )),
        (["runners", "--help"], ("review runners show ID",)),
    ],
)
def test_help_points_to_first_review_and_discovery(arguments, expected, monkeypatch, capsys):
    monkeypatch.setattr(cli, "_runner_implementations", lambda: pytest.fail("runner loaded"))
    with pytest.raises(SystemExit) as exc_info:
        cli.main(arguments)
    captured = capsys.readouterr()

    assert exc_info.value.code == 0
    for text in expected:
        assert text in " ".join(captured.out.split())
    assert captured.err == ""


def test_reviewers_help_explains_offline_discovery_and_examples_precede_options(capsys):
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["reviewers", "--help"])
    output = capsys.readouterr().out
    assert exc_info.value.code == 0
    assert "without a checkout or Codex credentials" in output
    examples = output.index("Examples:")
    options = output.index("options:")
    assert examples < options
    assert "review reviewers --runner codex" in output
    assert "review reviewers --format json" in output


def test_heterogeneous_reviewer_runner_sets_are_shown_per_row(monkeypatch, capsys):
    reviewers = {
        "codex-only": unrestricted_reviewer("codex-only", frozenset({"codex"})),
        "other-only": unrestricted_reviewer("other-only", frozenset({"other"})),
    }
    runners = {
        "codex": unrestricted_runner("codex", frozenset({"codex-only"})),
        "other": unrestricted_runner("other", frozenset({"other-only"})),
    }
    monkeypatch.setattr(cli, "_discovery_catalogs", lambda: (reviewers, runners, {}))
    assert cli.main(["reviewers"]) == 0
    output = capsys.readouterr().out
    assert "[runners: codex]" in output
    assert "[runners: other]" in output
    assert output.startswith("Available reviewers\n")

    assert cli.main(["reviewers", "--runner", "other"]) == 0
    filtered = capsys.readouterr()
    assert "codex-only" not in filtered.out
    assert "--reviewer other:other-only" in filtered.out
    assert filtered.err == ""


def test_target_skill_with_registered_name_does_not_affect_discovery(tmp_path, monkeypatch, capsys):
    skill = tmp_path / "grug" / "SKILL.md"
    skill.parent.mkdir()
    skill.write_text("---\ndescription: target-controlled description\n---\n")
    monkeypatch.chdir(tmp_path)

    assert cli.main(["reviewers", "--format", "json"]) == 0
    captured = capsys.readouterr()

    assert "target-controlled description" not in captured.out
    assert "Review the requested scope" in captured.out
    assert captured.err == ""

"""Drive both reviewers through the single-result CLI and offline reports."""

import io
import json
import logging
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from openai_codex import Sandbox
from openai_codex.models import ItemCompletedNotification, Notification, TurnCompletedNotification

import codex_reviewer
import review_json
from exp_codex_app_server.html_report import render_html
from exp_codex_app_server.markdown_report import render_markdown
from exp_codex_app_server.review_contract import ReviewResult, review_schema
from test_review_contract import EMPTY_REVIEW, TWO_LENS_REVIEW


def message(text, phase="final_answer"):
    event = ItemCompletedNotification.model_validate({
        "threadId": "thread", "turnId": "turn", "completedAtMs": 1,
        "item": {"type": "agentMessage", "text": text, "phase": phase, "id": "message"},
    })
    return Notification("item/completed", event)


def completion(status="completed"):
    event = TurnCompletedNotification.model_validate({
        "threadId": "thread",
        "turn": {"id": "turn", "items": [], "status": status},
    })
    return Notification("turn/completed", event)


def run_cli(*args):
    stdout, stderr = io.StringIO(), io.StringIO()
    with (
        patch.object(sys, "argv", ["review_json.py", *args]),
        patch.object(logging.root, "handlers", []),
        patch.object(logging.root, "level", logging.INFO),
        redirect_stdout(stdout),
        redirect_stderr(stderr),
    ):
        try:
            code = review_json.main()
        except SystemExit as error:
            code = error.code
    return code, stdout.getvalue(), stderr.getvalue()


class ReviewJsonCliTests(unittest.TestCase):
    def assert_reports(self, stdout, *expected):
        review = ReviewResult.model_validate_json(stdout)
        for render in (render_html, render_markdown):
            report = render(review)
            for text in expected:
                self.assertIn(text, report)

    def run_codex(self, events, *args):
        async def stream():
            for event in events:
                yield event

        self.turn = AsyncMock(return_value=SimpleNamespace(stream=stream))
        self.start = AsyncMock(return_value=SimpleNamespace(turn=self.turn))
        with (
            patch.object(codex_reviewer, "AsyncCodex") as sdk,
            patch.object(codex_reviewer, "discover_bundled_skills") as discover,
        ):
            sdk.return_value.__aenter__.return_value.thread_start = self.start
            discover.return_value = ["first skill", "second skill"]
            response = run_cli(".", *args)
            self.discovery = discover.await_args
        return response

    def test_request_and_attributed_review_cross_the_boundary(self):
        code, stdout, stderr = self.run_codex(
            [message(json.dumps(TWO_LENS_REVIEW)), completion()],
            "--reviewer", "grug-review", "--reviewer", "skeptic-review",
            "--scope", "current_changes", "--guidance", "Focus on request handling",
        )
        self.assertEqual(code, 0, stderr)
        self.assertEqual(json.loads(stdout), TWO_LENS_REVIEW)
        self.assert_reports(stdout, "Repeated full scan", "Grug, Skeptic", "src/records.py:8")
        self.assertIn("Reviewing", stderr)
        self.assertEqual(self.discovery.args[-1], ["grug-review", "skeptic-review"])
        self.assertEqual(self.start.await_args.kwargs["sandbox"], Sandbox.read_only)
        self.assertEqual(self.start.await_args.kwargs["cwd"], str(Path.cwd()))
        self.assertEqual(self.turn.await_args.kwargs["output_schema"], review_schema)
        prompt, *skills = self.turn.await_args.args[0]
        self.assertEqual(skills, ["first skill", "second skill"])
        self.assertIn("current changes", prompt.text)
        self.assertIn("Focus on request handling", prompt.text)
        self.assertIn("$grug-review", prompt.text)
        self.assertIn("$skeptic-review", prompt.text)

    def test_zero_findings_is_a_success_even_for_an_unphased_response(self):
        code, stdout, stderr = self.run_codex(
            [message(json.dumps(EMPTY_REVIEW), phase=None), completion()]
        )
        self.assertEqual(code, 0, stderr)
        self.assertEqual(json.loads(stdout), EMPTY_REVIEW)
        self.assert_reports(stdout, "No findings.")

    def test_only_a_valid_response_from_a_completed_turn_reaches_stdout(self):
        valid = json.dumps(TWO_LENS_REVIEW)
        cases = {
            "malformed": [message("{"), completion()],
            "incomplete result": [message('{"summary": "incomplete"}'), completion()],
            "failed": [message(valid), completion("failed")],
            "interrupted": [message(valid), completion("interrupted")],
            "truncated": [message(valid)],
            "missing": [completion()],
            "commentary": [message(valid, "commentary"), completion()],
            "partial": [message(valid, "partial_answer"), completion()],
            "invalid final": [message(valid, None), message("{}"), completion()],
        }
        for label, events in cases.items():
            with self.subTest(case=label):
                code, stdout, stderr = self.run_codex(events)
                self.assertNotEqual(code, 0)
                self.assertEqual(stdout, "")
                self.assertIn("Review failed", stderr)

    def test_pyproject_reports_the_first_syntax_error_then_a_clean_review(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pyproject.toml"
            args = (directory, "--engine", "pyproject")
            path.write_text("[project]\nname = invalid\n")
            code, stdout, stderr = run_cli(*args)
            self.assertEqual(code, 0, stderr)
            self.assertEqual(run_cli(*args, "--reviewer", "toml-syntax")[1], stdout)
            (finding,) = json.loads(stdout)["findings"]
            self.assertEqual(finding["reviewers"], ["TOML syntax"])
            self.assertIn("Invalid value", finding["evidence"])
            self.assert_reports(stdout, "TOML syntax", "Invalid value", "pyproject.toml:2 (head)")

            path.write_text('[project]\nname = "fixed"\n')
            code, stdout, stderr = run_cli(*args)
            self.assertEqual(code, 0, stderr)
            self.assertEqual(json.loads(stdout)["findings"], [])
            self.assert_reports(stdout, "TOML syntax", "No findings.")

    def test_pyproject_cannot_report_success_for_an_unperformed_check(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pyproject.toml"
            args = (directory, "--engine", "pyproject")

            def assert_failure(diagnostic, *options):
                code, stdout, stderr = run_cli(*args, *options)
                self.assertNotEqual(code, 0)
                self.assertEqual(stdout, "")
                self.assertIn(diagnostic, stderr)

            assert_failure("pyproject.toml")
            path.write_bytes(b"\xff")
            assert_failure("UTF-8")
            path.write_text("[project]\n")
            assert_failure("scope", "--scope", "current_changes")
            assert_failure("guidance", "--guidance", "Check dependencies")
            assert_failure("toml-syntax", "--reviewer", "grug-review")
            target = path.rename(path.with_name("other.toml"))
            path.symlink_to(target)
            assert_failure("regular file")


if __name__ == "__main__":
    unittest.main()

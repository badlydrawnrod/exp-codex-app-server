"""A session report must distinguish missing coverage from an empty selection."""

import json
import subprocess
import unittest

from pydantic import ValidationError

from exp_codex_app_server.html_report import render_html
from exp_codex_app_server.markdown_report import render_markdown
from exp_codex_app_server.review_session import SessionResult
from test_render_review import COMMAND
from test_review_contract import EMPTY_REVIEW, TWO_LENS_REVIEW

BOTH = {
    "reviewers": ["grug-review", "skeptic-review"],
    "status": "completed",
    "result": TWO_LENS_REVIEW,
    "error": None,
}
FAILED = {
    "reviewers": ["skeptic-review"],
    "status": "failed",
    "result": None,
    "error": "Unavailable <script> ![image](file:///example)",
}


def completed(lens, name):
    original = TWO_LENS_REVIEW["findings"][0]
    result = {
        "summary": f"{name} found one issue.",
        "reviewer_summaries": [{"reviewer": name, "summary": "Checked."}],
        "findings": [{**original, "reviewers": [name]}],
    }
    return {**BOTH, "reviewers": [lens], "result": result}


GRUG = completed("grug-review", "Grug")
SKEPTIC = completed("skeptic-review", "Skeptic")


class SessionReportTests(unittest.TestCase):
    def test_shared_attribution_and_independent_duplicates_survive_selection(self):
        together = SessionResult(mode="together", status="completed", runs=[BOTH])
        separate = SessionResult(mode="separate", status="completed", runs=[GRUG, SKEPTIC])
        before = separate.model_dump_json()
        for render in (render_html, render_markdown):
            shared = render(together, severity="medium")
            self.assertIn("Run 1 · grug-review, skeptic-review · completed", shared)
            self.assertIn("Grug, Skeptic", shared)
            self.assertNotIn("Run 2", shared)
            report = render(separate, severity="medium")
            self.assertIn("Run 1 · grug-review · completed", report)
            self.assertIn("Run 2 · skeptic-review · completed", report)
            self.assertEqual(report.count("Showing 1 of 1"), 2)
            self.assertEqual(report.count("src/records.py:8–9 (base)"), 2)
            self.assertIn("Grug found one issue.", report)
            self.assertIn("Skeptic found one issue.", report)
        html = render_html(separate)
        for target in ("run-1", "run-2", "finding-1", "finding-2"):
            self.assertEqual(html.count(f'id="{target}"'), 1)
            self.assertIn(f'href="#{target}"', html)
        self.assertEqual(separate.model_dump_json(), before)

    def test_partial_filter_does_not_claim_success_or_no_findings(self):
        session = SessionResult(mode="separate", status="partial", runs=[GRUG, FAILED])
        for fmt in ("html", "markdown"):
            report = subprocess.check_output(
                [*COMMAND, fmt, "--session", "--severity", "high"],
                input=session.model_dump_json(), text=True,
            )
            for text in (
                "Review session · partial · separate", "Run 1 · grug-review · completed",
                "Run 2 · skeptic-review · failed", "Unavailable &lt;script&gt;",
                "Severity filter · high", "Showing 0 of 1", "No findings match the filter.",
                "Original summaries (unfiltered)", "Grug found one issue.",
            ):
                self.assertIn(text, report)
            self.assertNotIn("No findings.", report)
            self.assertNotIn("Repeated full scan", report)
            self.assertNotIn('href="#finding-', report)
            if fmt == "markdown":
                self.assertNotIn("![image]", report)

    def test_empty_success_and_total_failure_are_distinct(self):
        empty = SessionResult(mode="together", status="completed", runs=[{**BOTH, "result": EMPTY_REVIEW}])
        failed = SessionResult(mode="separate", status="failed", runs=[FAILED])
        for render in (render_html, render_markdown):
            report = render(empty, severity="high")
            self.assertIn("Showing 0 of 0", report)
            self.assertIn("No findings.", report)
            self.assertNotIn("No findings match", report)
            failure = render(failed)
            self.assertIn("Review session · failed", failure)
            self.assertIn("Unavailable", failure)
            self.assertNotIn("No findings.", failure)

    def test_one_resolver_cannot_supply_evidence_for_multiple_runs(self):
        session = SessionResult(mode="separate", status="completed", runs=[GRUG, SKEPTIC])
        for render in (render_html, render_markdown):
            with self.assertRaisesRegex(ValueError, "resolver"):
                render(session, resolve=lambda location: self.fail("unexpected source read"))

    def test_invalid_sessions_cannot_claim_coverage(self):
        partial = {"mode": "separate", "status": "partial", "runs": [GRUG, FAILED]}
        for invalid in (
            {**partial, "status": "completed"},
            {**partial, "mode": "together"},
            {**partial, "runs": []},
            {**partial, "runs": [BOTH, FAILED]},
            {**partial, "runs": [SKEPTIC, FAILED]},
            {**partial, "runs": [GRUG, {**FAILED, "result": EMPTY_REVIEW}]},
            {**partial, "runs": [{**GRUG, "error": "failed"}, FAILED]},
        ):
            with self.subTest(session=invalid), self.assertRaises(ValidationError):
                SessionResult.model_validate(invalid)
        for args, data in (
            ([], partial),
            (["--session"], TWO_LENS_REVIEW),
            (["--session"], {**partial, "status": "completed"}),
            (["--session", "--severity", "urgent"], partial),
        ):
            result = subprocess.run(
                [*COMMAND, "html", *args], input=json.dumps(data), capture_output=True, text=True
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertTrue(result.stderr)


if __name__ == "__main__":
    unittest.main()

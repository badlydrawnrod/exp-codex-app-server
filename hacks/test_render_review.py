"""Consumer checks for the saved review experiment."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from exp_codex_app_server.html_report import render_html
from exp_codex_app_server.markdown_report import render_markdown
from exp_codex_app_server.review_contract import ReviewResult
from exp_codex_app_server.review_source import Resolution
from test_review_contract import EMPTY_REVIEW, TWO_LENS_REVIEW

COMMAND = [sys.executable, str(Path(__file__).with_name("render_review.py")), "--format"]


class SavedReportTests(unittest.TestCase):
    def test_file_and_pipe_preserve_review_without_source_access(self):
        review = ReviewResult.model_validate(TWO_LENS_REVIEW)
        review.findings[0].evidence = "Measured 15 scans."
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "review.json"
            path.write_text(review.model_dump_json())
            html = subprocess.check_output([*COMMAND, "html", path], cwd=directory, text=True)
            markdown = subprocess.check_output(
                [*COMMAND, "markdown"], input=path.read_text(), cwd=directory, text=True
            )
        with patch.object(Path, "read_bytes", side_effect=AssertionError("source read")):
            self.assertEqual(html, render_html(review))
            self.assertEqual(markdown, render_markdown(review))
        for report in (html, markdown):
            finding = review.findings[0]
            for value in (
                review.summary, finding.title, finding.description, finding.recommendation,
                finding.evidence, finding.impact, finding.confidence, "Medium", "Grug, Skeptic",
                "src/records.py:8–9 (base)", "src/records.py:12–15 (head)",
            ):
                self.assertIn(value, report)
            for item in review.reviewer_summaries:
                self.assertIn(item.summary, report)
            self.assertEqual(report.count("Unverified"), 2)
        self.assertIn('href="#finding-1"', html)
        self.assertIn('id="finding-1"', html)

    def test_invalid_inputs_produce_no_report(self):
        session = {"mode": "together", "status": "completed", "runs": []}
        for data in ("{", json.dumps(session)):
            result = subprocess.run(
                [*COMMAND, "markdown"], input=data, capture_output=True, text=True
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertIn("ReviewResult", result.stderr)

    def test_exact_severity_filter_preserves_order_and_the_original_review(self):
        original = TWO_LENS_REVIEW["findings"][0]
        findings = [
            original,
            {**original, "severity": "high", "title": "Higher severity"},
            {**original, "title": "Second scan"},
        ]
        review = ReviewResult.model_validate({**TWO_LENS_REVIEW, "findings": findings})
        for render in (render_html, render_markdown):
            report = render(review, severity="medium")
            self.assertIn("Showing 2 of 3", report)
            self.assertLess(report.index("Repeated full scan"), report.index("Second scan"))
            self.assertNotIn("Higher severity", report)
            self.assertIn("Higher severity", render(review))

    def test_empty_review(self):
        review = ReviewResult.model_validate(EMPTY_REVIEW)
        for render in (render_markdown, render_html):
            self.assertIn("No findings.", render(review))
        self.assertNotIn('href="#finding-', render_html(review))

    def test_review_and_source_text_cannot_introduce_markup(self):
        review = ReviewResult.model_validate(TWO_LENS_REVIEW)
        review.summary = "1. <script>alert(1)</script> ![image](https://example.org)\n> text"
        snippet = 'print(1)\n```\n</code><script>alert(2)</script>'

        def resolve(location):
            return Resolution("resolved", "pinned", snippet)

        html = render_html(review, resolve)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        markdown = render_markdown(review, resolve)
        self.assertNotIn("![image]", markdown)
        self.assertIn(r"1\. &lt;script&gt;alert(1)", markdown)
        self.assertIn("&gt; text", markdown)
        self.assertIn(f"````\n{snippet}\n````", markdown)

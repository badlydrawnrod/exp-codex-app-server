"""Check both report formats against the same saved review and source changes."""

import tempfile
import unittest
from pathlib import Path

from exp_codex_app_server.html_report import render_html
from exp_codex_app_server.markdown_report import render_markdown
from exp_codex_app_server.review_contract import ReviewResult
from exp_codex_app_server.review_source import ReviewedSource, source_resolver
from test_review_contract import TWO_LENS_REVIEW


def numbered_lines(prefix):
    return "".join(f"{prefix} line {number}.\n" for number in range(1, 21))


class ReportSourceTests(unittest.TestCase):
    def test_ambiguous_coordinates_cannot_select_a_snapshot(self):
        head = ReviewResult.model_validate(TWO_LENS_REVIEW).findings[0].locations[1]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.py"
            path.write_text(numbered_lines("first"))
            first = ReviewedSource.capture(head, path, kind="pinned", keep_excerpt=True)
            path.write_text(numbered_lines("second"))
            second = ReviewedSource.capture(head, path, kind="transient")
            result = source_resolver(first, second)(head)
            self.assertEqual(result.status, "unverified")
            self.assertIsNone(result.excerpt)

    def test_source_changes_with_and_without_saved_excerpts(self):
        cases = [
            ("unchanged", "resolved", "resolved"),
            ("insert above", "resolved", "stale"),
            ("delete working file", "resolved", "unavailable"),
            ("delete snapshot", "unavailable", "resolved"),
            ("replace snapshot", "unavailable", "resolved"),
        ]
        for change, pinned_status, working_status in cases:
            for keep in (False, True):
                with self.subTest(change=change, keep_excerpt=keep):
                    self.check_reports(change, keep, pinned_status, working_status)

    def check_reports(self, change, keep, pinned_status, working_status):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot = root / "snapshot.py"
            working = root / "working.py"
            snapshot.write_text(numbered_lines("base"))
            working.write_text(numbered_lines("head"))

            review = ReviewResult.model_validate(TWO_LENS_REVIEW)
            base, head = review.findings[0].locations
            resolve = source_resolver(
                ReviewedSource.capture(base, snapshot, kind="pinned", keep_excerpt=keep),
                ReviewedSource.capture(head, working, kind="transient", keep_excerpt=keep),
            )
            saved = root / "review.json"
            saved.write_text(review.model_dump_json())

            match change:
                case "insert above":
                    working.write_text("inserted line\n" + numbered_lines("head"))
                case "delete working file":
                    working.unlink()
                case "delete snapshot":
                    snapshot.unlink()
                case "replace snapshot":
                    snapshot.write_text(numbered_lines("replacement"))

            reloaded = ReviewResult.model_validate_json(saved.read_bytes())
            for render in (render_markdown, render_html):
                with self.subTest(renderer=render.__name__):
                    report = render(reloaded, resolve)
                    self.assertIn(f"Pinned · {pinned_status}", report)
                    self.assertIn(f"Transient · {working_status}", report)
                    self.assert_excerpt(report, "base", 8, 9, pinned_status, keep)
                    self.assert_excerpt(report, "head", 12, 15, working_status, keep)
                    self.assertNotIn("replacement line", report)
                    fallback = keep and change != "unchanged"
                    self.assertEqual(report.count("saved excerpt"), int(fallback))

    def assert_excerpt(self, report, prefix, start, end, status, keep):
        for number in range(1, 21):
            expected = start <= number <= end and (status == "resolved" or keep)
            marker = f"{prefix} line {number}."
            self.assertEqual(marker in report, expected, marker)

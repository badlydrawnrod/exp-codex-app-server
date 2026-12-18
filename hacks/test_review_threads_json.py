"""Exercise the session runner without starting Codex."""

import contextlib
import io
import json
import logging
import sys
import unittest
from copy import deepcopy
from unittest.mock import patch

from exp_codex_app_server.review_contract import ReviewResult
from exp_codex_app_server.review_session import SessionResult
from review_threads_json import main
from test_review_contract import TWO_LENS_REVIEW


class ControlledReviewer:
    def __init__(self, fail=()):
        self.fail = set(fail)
        self.requests = []

    async def __call__(self, request, on_activity):
        self.requests.append(request)
        await on_activity("controlled review started")
        if request.lenses in self.fail:
            raise RuntimeError("forced review failure")
        result = deepcopy(TWO_LENS_REVIEW)
        if len(request.lenses) == 1:
            reviewer = {"grug-review": "Grug", "skeptic-review": "Skeptic"}[request.lenses[0]]
            result["summary"] = f"{reviewer} found one issue."
            result["reviewer_summaries"] = [
                summary for summary in result["reviewer_summaries"]
                if summary["reviewer"] == reviewer
            ]
            result["findings"][0]["reviewers"] = [reviewer]
        return ReviewResult.model_validate(result)


class ReviewThreadsJsonTests(unittest.TestCase):
    def run_main(self, reviewer, *options):
        args = ["--reviewer", "grug-review", "--reviewer", "skeptic-review", *options]
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(sys, "argv", ["review_threads_json", ".", *args]),
            patch("review_threads_json.CodexReviewer", return_value=reviewer),
            patch.object(logging.root, "handlers", []),
            patch.object(logging.root, "level", logging.INFO),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            status = main()
        session = SessionResult.model_validate_json(stdout.getvalue())
        self.assertEqual(session.model_dump(mode="json"), json.loads(stdout.getvalue()))
        return status, session.model_dump(), stderr.getvalue()

    def test_together_preserves_both_lenses_attribution_and_json_output(self):
        reviewer = ControlledReviewer()
        status, session, stderr = self.run_main(
            reviewer, "--scope", "current_changes", "--guidance", "Focus on regressions"
        )

        self.assertEqual(status, 0)
        self.assertEqual(session["mode"], "together")
        self.assertEqual(session["status"], "completed")
        self.assertEqual(len(session["runs"]), 1)
        self.assertEqual(session["runs"][0]["reviewers"], ["grug-review", "skeptic-review"])
        self.assertEqual(session["runs"][0]["result"], TWO_LENS_REVIEW)
        self.assertEqual(reviewer.requests[0].lenses, ("grug-review", "skeptic-review"))
        self.assertEqual(reviewer.requests[0].scope, "current_changes")
        self.assertEqual(reviewer.requests[0].guidance, "Focus on regressions")
        self.assertIn("Grug, Skeptic: controlled review started", stderr)

    def test_separate_runs_keep_individual_results_and_attribution(self):
        reviewer = ControlledReviewer()
        status, session, stderr = self.run_main(reviewer, "--mode", "separate")

        self.assertEqual(status, 0)
        self.assertEqual(session["mode"], "separate")
        self.assertEqual(session["status"], "completed")
        self.assertEqual([run["reviewers"] for run in session["runs"]],
                         [["grug-review"], ["skeptic-review"]])
        self.assertEqual([request.lenses for request in reviewer.requests],
                         [("grug-review",), ("skeptic-review",)])
        self.assertEqual([run["result"]["findings"][0]["reviewers"] for run in session["runs"]],
                         [["Grug"], ["Skeptic"]])
        self.assertIn("Grug: controlled review started", stderr)
        self.assertIn("Skeptic: controlled review started", stderr)

    def test_one_separate_failure_is_reported_as_partial(self):
        reviewer = ControlledReviewer(fail={("skeptic-review",)})
        status, session, stderr = self.run_main(reviewer, "--mode", "separate")

        self.assertEqual(status, 1)
        self.assertEqual(session["status"], "partial")
        self.assertEqual([run["status"] for run in session["runs"]], ["completed", "failed"])
        self.assertEqual(session["runs"][0]["result"]["findings"][0]["reviewers"], ["Grug"])
        self.assertIsNone(session["runs"][1]["result"])
        self.assertEqual(session["runs"][1]["error"], "forced review failure")
        self.assertIn("Skeptic failed", stderr)

    def test_all_separate_failures_are_reported_as_failed(self):
        reviewer = ControlledReviewer(fail={("grug-review",), ("skeptic-review",)})
        status, session, _ = self.run_main(reviewer, "--mode", "separate")

        self.assertEqual(status, 1)
        self.assertEqual(session["status"], "failed")
        self.assertEqual([run["status"] for run in session["runs"]], ["failed", "failed"])
        self.assertTrue(all(run["result"] is None for run in session["runs"]))
        self.assertTrue(all(run["error"] == "forced review failure" for run in session["runs"]))


if __name__ == "__main__":
    unittest.main()

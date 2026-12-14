"""Focused checks for the provisional saved-session selector."""

from __future__ import annotations

import contextlib
from copy import deepcopy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from exp_codex_app_server.review_session import SessionResult
from review_artifact import capture_source, save_artifact
from select_findings import build_selection, main
import test_review_artifact
from test_review_threads_json import ControlledReviewer


class SelectFindingsTests(unittest.TestCase):
    def setUp(self):
        self.helper = test_review_artifact.ReviewArtifactTests()

    def test_severity_selection_carries_complete_coverage_and_distinct_same_title_refs(self):
        session = self.helper.run_session(ControlledReviewer())
        payload = session.model_dump(mode="json")
        first = payload["runs"][0]["result"]["findings"][0]
        first["severity"] = "high"
        second = deepcopy(first)
        second["description"] += " A separate observation with the same title."
        second["severity"] = "high"
        payload["runs"][0]["result"]["findings"].append(second)
        artifact = self.helper.make_artifact(SessionResult.model_validate(payload))

        selection = build_selection(artifact, ["high"])
        self.assertEqual(selection["criteria"], {"severities": ["high"]})
        self.assertEqual(selection["coverage"]["status"], "completed")
        run_coverage = selection["coverage"]["runs"][0]
        self.assertEqual(run_coverage["run_index"], 1)
        self.assertEqual(run_coverage["reviewers"], ["grug-review", "skeptic-review"])
        self.assertEqual(run_coverage["status"], "completed")
        self.assertIsNone(run_coverage["error"])
        self.assertEqual(run_coverage["findings_available"], 2)
        self.assertEqual(run_coverage["findings_selected"], 2)
        self.assertEqual(len(selection["items"]), 2)
        self.assertEqual(selection["items"][0]["finding"]["title"],
                         selection["items"][1]["finding"]["title"])
        refs = [item["reference"] for item in selection["items"]]
        self.assertEqual(refs[0]["run_id"], run_coverage["run_id"])
        self.assertNotEqual(refs[0]["finding_id"], refs[1]["finding_id"])
        self.assertEqual([ref["finding_index"] for ref in refs], [1, 2])
        payload["runs"][0]["result"]["findings"].reverse()
        reordered = build_selection(
            self.helper.make_artifact(SessionResult.model_validate(payload)), ["high"]
        )
        self.assertEqual(
            {item["reference"]["finding_id"] for item in selection["items"]},
            {item["reference"]["finding_id"] for item in reordered["items"]},
        )
        self.assertEqual(selection["intent"]["request"]["guidance"], "Focus on regressions")
        self.assertIn("recommendation", selection["items"][0]["finding"])

    def test_partial_coverage_zero_match_and_empty_success_are_explicit(self):
        with patch("review_threads_json.logger.exception"):
            partial = self.helper.make_artifact(self.helper.run_session(
                ControlledReviewer(fail={("skeptic-review",)}), mode="separate"
            ))
        selection = build_selection(partial, ["info"])
        self.assertEqual(selection["coverage"]["status"], "partial")
        self.assertEqual([run["status"] for run in selection["coverage"]["runs"]],
                         ["completed", "failed"])
        self.assertEqual([run["findings_selected"] for run in selection["coverage"]["runs"]], [0, 0])
        self.assertEqual(selection["items"], [])

        with patch("review_threads_json.logger.exception"):
            failed = self.helper.make_artifact(self.helper.run_session(
                ControlledReviewer(fail={("grug-review",), ("skeptic-review",)}), mode="separate"
            ))
        failed_selection = build_selection(failed, ["high"])
        self.assertEqual(failed_selection["coverage"]["status"], "failed")
        self.assertEqual([run["findings_available"] for run in failed_selection["coverage"]["runs"]], [0, 0])
        self.assertEqual(failed_selection["items"], [])

        empty_payload = self.helper.run_session(ControlledReviewer()).model_dump(mode="json")
        empty_payload["runs"][0]["result"]["findings"] = []
        empty = self.helper.make_artifact(SessionResult.model_validate(empty_payload))
        empty_selection = build_selection(empty, ["high"])
        self.assertEqual(empty_selection["coverage"]["status"], "completed")
        self.assertEqual(empty_selection["coverage"]["runs"][0]["findings_available"], 0)
        self.assertEqual(empty_selection["items"], [])

    def test_source_capture_is_included_as_unverified_without_opening_reported_path(self):
        artifact = self.helper.make_artifact(self.helper.run_session(ControlledReviewer()))
        location = artifact.intent.session.runs[0].result.findings[0].locations[0]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trusted.py"
            path.write_text(test_review_artifact.numbered_source(), encoding="utf-8")
            artifact = capture_source(
                artifact, run_index=1, location=location, trusted_path=path,
                kind="pinned", keep_excerpt=True,
            )

        item = build_selection(artifact)["items"][0]
        self.assertEqual(item["evidence"]["source_status"], "unverified")
        source = item["source_evidence"][0]
        self.assertEqual(source["status"], "unverified")
        self.assertEqual(source["kind"], "pinned")
        self.assertEqual(len(source["digest"]), 64)
        self.assertTrue(source["saved_excerpt"])
        self.assertEqual(json.loads(json.dumps(item))["reference"], item["reference"])

    def test_missing_capture_is_unverified_not_a_claim_that_source_is_unavailable(self):
        artifact = self.helper.make_artifact(self.helper.run_session(ControlledReviewer()))
        item = build_selection(artifact)["items"][0]
        self.assertEqual(item["evidence"]["source_status"], "unverified")
        self.assertEqual(item["source_evidence"][0]["status"], "unverified")
        self.assertIsNone(item["source_evidence"][0]["digest"])

    def test_cli_emits_only_valid_selection_json(self):
        artifact = self.helper.make_artifact(self.helper.run_session(ControlledReviewer()))
        severity = artifact.intent.session.runs[0].result.findings[0].severity
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "review.json"
            save_artifact(path, artifact)
            output = io.StringIO()
            with (
                patch.object(sys, "argv", ["select_findings", str(path), "--severity", severity]),
                contextlib.redirect_stdout(output),
            ):
                status = main()

        selection = json.loads(output.getvalue())
        self.assertEqual(status, 0)
        self.assertEqual(selection["format"], "codex-review-selection/experimental-1")
        self.assertEqual(selection["criteria"]["severities"], [severity])
        self.assertEqual(selection["items"][0]["finding"]["severity"], severity)


if __name__ == "__main__":
    unittest.main()

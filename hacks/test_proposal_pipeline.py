"""End-to-end checks for saved-artifact selection and standalone proposals."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from intent_artifact import IntentRequest
from review_artifact import ReviewArtifact, capture_source, save_artifact
from test_review_contract import TWO_LENS_REVIEW

from exp_codex_app_server.review_session import SessionResult

ROOT = Path(__file__).resolve().parents[1]
SELECTOR = ROOT / "hacks" / "select_findings.py"
PROPOSER = ROOT / "hacks" / "propose_fixes.py"


def finding(*, severity="high", title="Same title", description="Finding A", evidence="Evidence A", recommendation="Change A.", path="src/a.py"):
    value = deepcopy(TWO_LENS_REVIEW["findings"][0])
    value.update({
        "title": title,
        "severity": severity,
        "description": description,
        "evidence": evidence,
        "recommendation": recommendation,
        "locations": [{"path": path, "side": "head", "start_line": 1, "end_line": 2}],
    })
    return value


def artifact_for(findings, *, status="completed", reviewers=("grug-review", "skeptic-review"), error=None):
    if status == "failed":
        run = {"reviewers": list(reviewers), "status": "failed", "result": None, "error": error or "controlled failure"}
        session_status = "failed"
    else:
        result = deepcopy(TWO_LENS_REVIEW)
        result["findings"] = deepcopy(findings)
        run = {"reviewers": list(reviewers), "status": "completed", "result": result, "error": None}
        session_status = status
    session = SessionResult.model_validate({"mode": "together", "status": session_status, "runs": [run]})
    return ReviewArtifact.from_session(
        session=session,
        request=IntentRequest(target="/trusted/project", scope="current_changes", guidance="Check regressions", lenses=list(reviewers)),
        reviewer="controlled-reviewer",
    )


class ProposalPipelineTests(unittest.TestCase):
    def setUp(self):
        self.environment = dict(os.environ)
        existing = self.environment.get("PYTHONPATH", "")
        self.environment["PYTHONPATH"] = os.pathsep.join(
            [str(ROOT / "src"), str(ROOT / "hacks"), existing]
        )

    def run_json(self, command):
        result = subprocess.run(
            [sys.executable, *map(str, command)], cwd=ROOT, env=self.environment,
            check=True, capture_output=True, text=True,
        )
        return json.loads(result.stdout)

    def pipeline(self, artifact_path, selection_path, *, severities=("high",), sources=()):
        selector_command = [SELECTOR, artifact_path]
        for severity in severities:
            selector_command.extend(["--severity", severity])
        selection = self.run_json(selector_command)
        selection_path.write_text(json.dumps(selection), encoding="utf-8")
        proposal = self.run_json([PROPOSER, selection_path, *sum((["--source", source] for source in sources), [])])
        return selection, proposal

    def test_saved_artifact_to_standalone_proposal_preserves_run_finding_and_evidence_after_reorder(self):
        first = finding(description="First observation", evidence="First support", recommendation="First fix.", path="src/first.py")
        second = finding(description="Second observation", evidence="Second support", recommendation="Second fix.", path="src/second.py")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outputs = []
            for ordered in ([first, second], [second, first]):
                saved = root / f"review-{len(outputs)}.json"
                selected_path = root / f"selection-{len(outputs)}.json"
                save_artifact(saved, artifact_for(ordered))
                selection, proposal = self.pipeline(saved, selected_path)
                self.assertEqual(selection["coverage"]["status"], "completed")
                self.assertEqual(proposal["selection_outcome"], "selected_findings")
                self.assertEqual(len(proposal["proposals"]), 2)
                self.assertTrue(all(p["reference"]["run_index"] == 1 for p in proposal["proposals"]))
                self.assertTrue(all(p["reference"].get("run_id") for p in proposal["proposals"]))
                selected_by_id = {
                    item["reference"]["finding_id"]: item
                    for item in selection["items"]
                }
                for proposal_item in proposal["proposals"]:
                    selected_item = selected_by_id[proposal_item["reference"]["finding_id"]]
                    self.assertEqual(proposal_item["reference"], selected_item["reference"])
                    self.assertEqual(proposal_item["proposal"], selected_item["finding"]["recommendation"])
                    self.assertEqual(proposal_item["supporting_evidence"], selected_item["finding"]["evidence"])
                outputs.append({p["reference"]["finding_id"]: (p["proposal"], p["supporting_evidence"], p["reference"]["finding_index"]) for p in proposal["proposals"]})
            self.assertEqual({key: value[:2] for key, value in outputs[0].items()}, {key: value[:2] for key, value in outputs[1].items()})
            self.assertNotEqual(outputs[0][next(iter(outputs[0]))][2], outputs[1][next(iter(outputs[0]))][2])

    def test_coverage_outcomes_distinguish_empty_success_zero_match_partial_and_failure(self):
        # Build a genuine partial session with one completed and one failed run.
        partial_session = SessionResult.model_validate({
            "mode": "separate", "status": "partial", "runs": [
                {"reviewers": ["grug-review"], "status": "completed", "result": {**deepcopy(TWO_LENS_REVIEW), "findings": [finding(severity="low")]}, "error": None},
                {"reviewers": ["skeptic-review"], "status": "failed", "result": None, "error": "controlled failure"},
            ],
        })
        partial = ReviewArtifact.from_session(session=partial_session, request=IntentRequest(target="/trusted/project", scope="current_changes", guidance="Check regressions", lenses=["grug-review", "skeptic-review"]), reviewer="controlled-reviewer")
        failed_session = SessionResult.model_validate({"mode": "separate", "status": "failed", "runs": [
            {"reviewers": ["grug-review"], "status": "failed", "result": None, "error": "controlled failure"},
            {"reviewers": ["skeptic-review"], "status": "failed", "result": None, "error": "controlled failure"},
        ]})
        failed = ReviewArtifact.from_session(session=failed_session, request=IntentRequest(target="/trusted/project", scope="current_changes", guidance="Check regressions", lenses=["grug-review", "skeptic-review"]), reviewer="controlled-reviewer")
        cases = [
            (artifact_for([]), ("high",), "empty_success"),
            (artifact_for([finding(severity="low")]), ("high",), "zero_matches"),
            (partial, ("high",), "partial_coverage"),
            (failed, ("high",), "total_failure"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for index, (artifact, severities, expected) in enumerate(cases):
                with self.subTest(expected=expected):
                    saved, selection_path = root / f"{index}.json", root / f"selection-{index}.json"
                    save_artifact(saved, artifact)
                    _, proposal = self.pipeline(saved, selection_path, severities=severities)
                    self.assertEqual(proposal["selection_outcome"], expected)

    def test_changed_source_after_save_is_reported_and_proposer_leaves_target_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "working.py"
            source.write_text("old source\nsecond old line\n", encoding="utf-8")
            artifact = artifact_for([finding(path="src/a.py")])
            location = artifact.intent.session.runs[0].result.findings[0].locations[0]
            artifact = capture_source(artifact, run_index=1, location=location, trusted_path=source, kind="transient", keep_excerpt=True)
            saved = root / "review.json"
            selection_path = root / "selection.json"
            save_artifact(saved, artifact)
            source.write_text("changed after save\nsecond changed line\n", encoding="utf-8")
            before = hashlib.sha256(source.read_bytes()).hexdigest()
            _, proposal = self.pipeline(saved, selection_path, sources=[f"src/a.py={source}"])
            after = hashlib.sha256(source.read_bytes()).hexdigest()
            self.assertEqual(before, after)
            self.assertEqual(proposal["proposals"][0]["source_status"], "changed")
            self.assertEqual(proposal["proposals"][0]["status"], "needs_re_review")
            self.assertEqual(
                proposal["proposals"][0]["source_evidence"][0]["saved_excerpt"],
                "old source\nsecond old line",
            )

    def test_missing_capture_is_explained_without_claiming_verified_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            saved, selection_path = root / "review.json", root / "selection.json"
            save_artifact(saved, artifact_for([finding()]))
            _, proposal = self.pipeline(saved, selection_path)
            result = proposal["proposals"][0]
            self.assertIn(result["source_status"], {"missing", "unverified", "unavailable"})
            self.assertNotEqual(result["status"], "review_required")
            self.assertTrue(result["reason"])
            self.assertIn("capture", result["reason"].lower())


if __name__ == "__main__":
    unittest.main()

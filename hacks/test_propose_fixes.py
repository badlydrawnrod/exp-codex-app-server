"""Focused checks for the standalone proposal consumer."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from propose_fixes import PROPOSAL_FORMAT, propose, validate_selection


def selection(*, items=None, statuses=("completed",), available=None):
    runs = [
        {"run_index": i, "reviewers": [f"reviewer-{i}"], "status": status,
         "error": "failed" if status == "failed" else None,
         "findings_selected": len(items or []),
         "findings_available": (len(items or []) if available is None else available)}
        for i, status in enumerate(statuses, 1)
    ]
    return {
        "format": "codex-review-selection/experimental-1",
        "session_id": "session-123",
        "criteria": {"severities": ["high"]},
        "intent": {"request": {}, "reviewer": "test"},
        "coverage": {"mode": "separate", "status": "partial" if "failed" in statuses else "completed", "runs": runs},
        "items": items or [],
    }


def item(evidence):
    return {
        "reference": {"run_index": 1, "finding_index": 1, "finding_id": "f-abc"},
        "finding": {
            "title": "Validate input", "severity": "high", "description": "Input can be invalid",
            "recommendation": "Validate the input before use.", "reviewers": ["skeptic"],
            "locations": [{"path": "app.py", "side": "head", "start_line": 3, "end_line": 4}],
            "evidence": "The value reaches the parser unchecked.", "impact": None, "confidence": "established",
        },
        "evidence": {"source_status": "saved_capture" if evidence else "unverified", "kind": "pinned", "excerpt": evidence},
        "source_evidence": [{
            "location": {"path": "app.py", "side": "head", "start_line": 3, "end_line": 4},
            "status": "unverified", "kind": "pinned" if evidence is not None else None,
            "digest": hashlib.sha256(evidence.encode()).hexdigest() if evidence is not None else None,
            "saved_excerpt": evidence,
        }],
    }


class ProposalConsumerTests(unittest.TestCase):
    def test_recommendation_is_traceable_and_not_misrepresented_as_a_patch(self):
        payload = selection(items=[item("line 3\n")])
        result = propose(payload)
        proposal = result["proposals"][0]
        self.assertEqual(PROPOSAL_FORMAT, result["format"])
        self.assertEqual(payload["items"][0]["reference"], proposal["reference"])
        self.assertEqual("Validate the input before use.", proposal["proposal"])
        self.assertIsNone(proposal["implementation"])
        self.assertEqual("needs_current_source_check", proposal["status"])

    def test_caller_supplied_unchanged_and_changed_sources_are_read_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "caller-selected.py"
            path.write_text("line 3\n", encoding="utf-8")
            payload = selection(items=[item("line 3\n")])
            result = propose(payload, {"app.py": path})
            self.assertEqual("matches_capture", result["proposals"][0]["source_status"])
            original = path.read_text(encoding="utf-8")
            path.write_text("changed line\n", encoding="utf-8")
            changed = propose(payload, {"app.py": path})
            self.assertEqual("changed", changed["proposals"][0]["source_status"])
            self.assertEqual("needs_re_review", changed["proposals"][0]["status"])
            self.assertEqual("changed line\n", path.read_text(encoding="utf-8"))
            self.assertNotEqual(original, path.read_text(encoding="utf-8"))

    def test_empty_success_zero_matches_partial_and_total_failure_are_distinct(self):
        self.assertEqual("empty_success", propose(selection())["selection_outcome"])
        self.assertEqual("zero_matches", propose(selection(available=2))["selection_outcome"])
        self.assertEqual("partial_coverage", propose(selection(statuses=("completed", "failed")))["selection_outcome"])
        self.assertEqual("total_failure", propose(selection(statuses=("failed",)))["selection_outcome"])
        self.assertEqual("selected_findings", propose(selection(items=[item(None)]))["selection_outcome"])

    def test_missing_evidence_keeps_recommendation_but_calls_out_gap(self):
        result = propose(selection(items=[item(None)]))
        proposal = result["proposals"][0]
        self.assertEqual("needs_evidence", proposal["status"])
        self.assertIn("no uniquely bound saved source capture", proposal["reason"])

    def test_standalone_cli_reads_selection_without_producer_imports(self):
        with tempfile.TemporaryDirectory() as directory:
            selection_path = Path(directory) / "selection.json"
            selection_path.write_text(json.dumps(selection(items=[item(None)])), encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("propose_fixes.py")), str(selection_path)],
                check=True, capture_output=True, text=True,
            )
            output = json.loads(completed.stdout)
            self.assertEqual("session-123", output["session_id"])
            self.assertEqual("needs_evidence", output["proposals"][0]["status"])

    def test_cli_reports_changed_explicit_source_without_modifying_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            selection_path = root / "selection.json"
            current = root / "app.py"
            current.write_text("current edited source\n", encoding="utf-8")
            before = current.read_bytes()
            selection_path.write_text(
                json.dumps(selection(items=[item("saved source\n")])), encoding="utf-8"
            )
            completed = subprocess.run(
                [
                    sys.executable, str(Path(__file__).with_name("propose_fixes.py")),
                    str(selection_path), "--source", f"app.py={current}",
                ],
                check=True, capture_output=True, text=True,
            )
            output = json.loads(completed.stdout)
            self.assertEqual("changed", output["proposals"][0]["source_status"])
            self.assertEqual("needs_re_review", output["proposals"][0]["status"])
            self.assertEqual(before, current.read_bytes())

    def test_rejects_unexpected_selection_contract(self):
        with self.assertRaises(ValueError):
            validate_selection({"format": "review-result/1"})

    def test_abstention_retains_evidence_and_reference(self):
        payload = selection(items=[item("line 3\n")])
        payload["items"][0]["finding"]["recommendation"] = ""
        result = propose(payload)
        proposal = result["proposals"][0]
        self.assertEqual("abstained", proposal["status"])
        self.assertEqual(payload["items"][0]["reference"], proposal["reference"])
        self.assertEqual(payload["items"][0]["finding"]["evidence"], proposal["supporting_evidence"])
        self.assertEqual(payload["items"][0]["source_evidence"], proposal["source_evidence"])

    def test_rejects_duplicate_coordinates_and_out_of_range_finding_index(self):
        payload = selection(items=[item(None), item(None)])
        payload["items"][1]["reference"]["finding_index"] = 1
        with self.assertRaisesRegex(ValueError, "references must be unique"):
            validate_selection(payload)
        payload = selection(items=[item(None)])
        payload["items"][0]["reference"]["finding_index"] = 2
        with self.assertRaisesRegex(ValueError, "exceeds findings_available"):
            validate_selection(payload)


if __name__ == "__main__":
    unittest.main()

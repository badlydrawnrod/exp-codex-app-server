"""Check the provisional intent artifact with no reviewer execution."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from exp_codex_app_server.review_session import SessionResult
from intent_artifact import IntentArtifact, IntentRequest, load_artifact, save_artifact


ROOT = Path(__file__).resolve().parents[1]
TARGET = "/absent/original/checkout"


def partial_session(*, attributed: bool = True) -> SessionResult:
    finding = {
        "title": "Unvalidated input",
        "severity": "medium",
        "description": "The value is used before validation.",
        "recommendation": "Validate the value first.",
        "reviewers": ["Grug"] if attributed else [],
        "locations": [],
        "evidence": None,
        "impact": None,
        "confidence": None,
    }
    return SessionResult.model_validate({
        "mode": "separate",
        "status": "partial",
        "runs": [
            {
                "reviewers": ["grug-review"],
                "status": "completed",
                "result": {
                    "summary": "One issue found.",
                    "reviewer_summaries": [{"reviewer": "Grug", "summary": "One issue."}],
                    "findings": [finding],
                },
                "error": None,
            },
            {
                "reviewers": ["skeptic-review"],
                "status": "failed",
                "result": None,
                "error": "review timed out",
            },
        ],
    })


def artifact(*, scope="repository", guidance="", attribution=True):
    return IntentArtifact(
        request=IntentRequest(
            target=TARGET,
            scope=scope,
            guidance=guidance,
            lenses=["grug-review", "skeptic-review"],
        ),
        reviewer="codex-reviewer",
        session=partial_session(attributed=attribution),
    )


class IntentArtifactTests(unittest.TestCase):
    def test_scope_and_guidance_survive_independently_with_unchanged_findings(self):
        baseline = artifact()
        changed_scope = artifact(scope="current_changes")
        changed_guidance = artifact(guidance="Focus on regressions")

        self.assertEqual(baseline.session, changed_scope.session)
        self.assertEqual(baseline.session, changed_guidance.session)
        self.assertEqual(baseline.request.scope, "repository")
        self.assertEqual(changed_scope.request.scope, "current_changes")
        self.assertEqual(baseline.request.guidance, "")
        self.assertEqual(changed_guidance.request.guidance, "Focus on regressions")
        self.assertEqual(baseline.request.target, TARGET)
        self.assertEqual(baseline.request.lenses, ["grug-review", "skeptic-review"])
        self.assertEqual(baseline.reviewer, "codex-reviewer")

    def test_round_trip_keeps_partial_failure_and_missing_attribution(self):
        saved = artifact(attribution=False)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "review.json"
            save_artifact(path, saved)
            loaded = load_artifact(path)

        self.assertEqual(loaded, saved)
        self.assertEqual(loaded.session.mode, "separate")
        self.assertEqual(loaded.session.status, "partial")
        self.assertEqual(loaded.session.runs[0].result.findings[0].reviewers, [])
        self.assertEqual(loaded.session.runs[1].error, "review timed out")

    def test_single_run_round_trip(self):
        run = partial_session().runs[0].model_dump(mode="json")
        session = SessionResult.model_validate({"mode": "together", "status": "completed", "runs": [run]})
        saved = IntentArtifact(request=IntentRequest(target=TARGET, scope="repository", guidance="", lenses=["grug-review"]), reviewer="codex-reviewer", session=session)
        self.assertEqual(IntentArtifact.model_validate_json(saved.model_dump_json()), saved)

    def test_fresh_offline_process_inspects_saved_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            path = temp / "review.json"
            save_artifact(path, artifact(scope="current_changes", guidance="Check safety", attribution=False))
            env = os.environ.copy()
            env["PYTHONPATH"] = os.pathsep.join((str(ROOT / "src"), str(ROOT / "hacks")))
            # The command starts away from the target and never imports a reviewer.
            result = subprocess.run(
                [sys.executable, str(ROOT / "hacks" / "intent_artifact.py"), str(path)],
                cwd=temp,
                env=env,
                check=True,
                capture_output=True,
                text=True,
            )

        output = json.loads(result.stdout)
        self.assertEqual(output["request"], {
            "target": TARGET,
            "scope": "current_changes",
            "guidance": "Check safety",
            "lenses": ["grug-review", "skeptic-review"],
        })
        self.assertEqual(output["reviewer"], "codex-reviewer")
        self.assertEqual(output["session"]["mode"], "separate")
        self.assertEqual(output["session"]["status"], "partial")
        self.assertEqual(output["session"]["runs"][0]["result"]["findings"][0]["reviewers"], [])
        self.assertEqual(output["session"]["runs"][1]["error"], "review timed out")


if __name__ == "__main__":
    unittest.main()

"""Controlled integration checks for the combined review artifact wrapper."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from exp_codex_app_server.review_session import SessionResult
from intent_artifact import IntentRequest
from review_artifact import (
    ReviewArtifact,
    capture_source,
    load_artifact,
    resolve_source,
    save_artifact,
)
from test_experiment_fixtures import ControlledReviewer, controlled_session, numbered_source


ROOT = Path(__file__).resolve().parents[1]
TARGET = "/absent/original/checkout"


class ReviewArtifactTests(unittest.TestCase):
    def run_session(self, reviewer, mode="together"):
        return controlled_session(reviewer, mode)

    def make_artifact(self, session):
        return ReviewArtifact.from_session(
            session=session,
            request=IntentRequest(
                target=TARGET,
                scope="current_changes",
                guidance="Focus on regressions",
                lenses=["grug-review", "skeptic-review"],
            ),
            reviewer="codex-reviewer",
        )

    def test_controlled_review_capture_round_trip_and_fresh_process(self):
        session = self.run_session(ControlledReviewer())
        self.assertEqual(session.status, "completed")
        artifact = self.make_artifact(session)
        location = session.runs[0].result.findings[0].locations[0]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            trusted_source = root / "known.py"
            trusted_source.write_text(numbered_source(), encoding="utf-8")
            artifact = capture_source(
                artifact,
                run_index=1,
                location=location,
                trusted_path=trusted_source,
                kind="pinned",
                keep_excerpt=True,
            )
            saved = root / "review.json"
            save_artifact(saved, artifact)
            self.assertEqual(load_artifact(saved), artifact)

            script = """
import sys
from pathlib import Path
from exp_codex_app_server.review_contract import SourceLocation
from review_artifact import load_artifact, resolve_source
artifact = load_artifact(Path(sys.argv[1]))
location = artifact.intent.session.runs[0].result.findings[0].locations[0]
resolved = resolve_source(artifact, run_index=1, location=location, trusted_path=Path(sys.argv[2]))
print(artifact.intent.request.target, artifact.intent.reviewer, artifact.session_id)
print(resolved.status, resolved.kind, resolved.excerpt)
"""
            environment = dict(os.environ)
            environment["PYTHONPATH"] = os.pathsep.join(
                [str(ROOT / "src"), str(ROOT / "hacks"), environment.get("PYTHONPATH", "")]
            )
            output = subprocess.run(
                [sys.executable, "-c", script, str(saved), str(trusted_source)],
                cwd=root,
                env=environment,
                check=True,
                capture_output=True,
                text=True,
            ).stdout
        self.assertIn(TARGET, output)
        self.assertIn("codex-reviewer", output)
        self.assertIn("resolved pinned source line 8\nsource line 9", output)

    def test_identical_content_session_with_different_identity_cannot_reuse_sources(self):
        session = self.run_session(ControlledReviewer())
        original = self.make_artifact(session)
        location = session.runs[0].result.findings[0].locations[0]
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "known.py"
            source.write_text(numbered_source(), encoding="utf-8")
            captured = capture_source(
                original, run_index=1, location=location, trusted_path=source,
                kind="transient",
            )

        same_content_new_session = self.make_artifact(SessionResult.model_validate_json(
            session.model_dump_json()
        ))
        self.assertEqual(
            same_content_new_session.intent.session,
            captured.intent.session,
        )
        self.assertNotEqual(same_content_new_session.session_id, captured.session_id)
        transplanted = same_content_new_session.model_copy(update={
            "sources": captured.sources,
            "source_session_id": captured.source_session_id,
        })
        result = resolve_source(
            transplanted,
            run_index=1,
            location=location,
            trusted_path=source,
        )
        self.assertEqual(result.status, "unverified")
        with self.assertRaises(ValueError):
            ReviewArtifact.model_validate({
                **same_content_new_session.model_dump(mode="python"),
                "sources": captured.sources,
                "source_session_id": captured.source_session_id,
            })

    def test_single_completed_and_partial_sessions_keep_intent_and_outcomes(self):
        single = self.make_artifact(self.run_session(ControlledReviewer()))
        self.assertEqual(single.intent.session.mode, "together")
        self.assertEqual(single.intent.session.status, "completed")
        self.assertEqual(len(single.intent.session.runs), 1)

        partial = self.make_artifact(self.run_session(
            ControlledReviewer(fail={("skeptic-review",)}), mode="separate"
        ))
        self.assertEqual(partial.intent.session.mode, "separate")
        self.assertEqual(partial.intent.session.status, "partial")
        self.assertEqual(
            [run.status for run in partial.intent.session.runs],
            ["completed", "failed"],
        )
        self.assertEqual(partial.intent.request.lenses, ["grug-review", "skeptic-review"])


if __name__ == "__main__":
    unittest.main()

"""Tests for independently serialized, per-run source capture artifacts."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from source_artifact import SourceArtifact, capture_source, resolve_source
from test_review_contract import TWO_LENS_REVIEW

from exp_codex_app_server.review_contract import SourceLocation
from exp_codex_app_server.review_session import SessionResult


def make_session():
    first = deepcopy(TWO_LENS_REVIEW)
    second = deepcopy(TWO_LENS_REVIEW)
    second["summary"] = "A separate run with the same coordinates."
    return SessionResult.model_validate({
        "mode": "separate",
        "status": "completed",
        "runs": [
            {"reviewers": ["first"], "status": "completed", "result": first, "error": None},
            {"reviewers": ["second"], "status": "completed", "result": second, "error": None},
        ],
    })


def numbered_content(prefix):
    return "".join(f"{prefix} line {line}\n" for line in range(1, 21))


class SourceArtifactTests(unittest.TestCase):
    def setUp(self):
        self.session = make_session()
        self.location = self.session.runs[0].result.findings[0].locations[0]

    def test_round_trip_and_fresh_process_resolution(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "reviewed.py"
            path.write_text(numbered_content("source"))
            artifact = capture_source(
                self.session, SourceArtifact(), run_index=1, location=self.location,
                trusted_path=path, kind="transient", keep_excerpt=True,
            )
            artifact_path = root / "artifact.json"
            session_path = root / "session.json"
            artifact_path.write_text(artifact.to_json())
            session_path.write_text(self.session.model_dump_json())

            script = """
import sys
from pathlib import Path
from exp_codex_app_server.review_session import SessionResult
from exp_codex_app_server.review_source import location_label
from source_artifact import SourceArtifact, resolve_source
session = SessionResult.model_validate_json(Path(sys.argv[1]).read_bytes())
artifact = SourceArtifact.from_json(Path(sys.argv[2]).read_bytes())
location = session.runs[0].result.findings[0].locations[0]
resolution = resolve_source(session, artifact, run_index=1, location=location, trusted_path=Path(sys.argv[3]))
print(resolution.status, resolution.kind, resolution.excerpt, location_label(location))
"""
            environment = dict(os.environ)
            environment["PYTHONPATH"] = os.pathsep.join(
                [str(Path.cwd() / "src"), str(Path.cwd() / "hacks"), environment.get("PYTHONPATH", "")]
            )
            result = subprocess.run(
                [sys.executable, "-c", script, str(session_path), str(artifact_path), str(path)],
                check=True, capture_output=True, text=True, env=environment,
            )
            self.assertIn("resolved transient", result.stdout)
            self.assertIn("src/records.py:8–9 (base)", result.stdout)
            self.assertEqual(artifact.captures[0].location, self.location)
            self.assertEqual(artifact.captures[0].saved_excerpt, "source line 8\nsource line 9")

    def test_changed_deleted_pinned_and_transient_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.py"
            original = numbered_content("old")
            path.write_text(original)
            transient = capture_source(
                self.session, SourceArtifact(), run_index=1, location=self.location,
                trusted_path=path, kind="transient", keep_excerpt=True,
            )
            pinned = capture_source(
                self.session, SourceArtifact(), run_index=1, location=self.location,
                trusted_path=path, kind="pinned", keep_excerpt=True,
            )
            path.write_text(numbered_content("changed"))
            self.assertEqual(resolve_source(
                self.session, transient, run_index=1, location=self.location, trusted_path=path
            ).status, "stale")
            self.assertEqual(resolve_source(
                self.session, pinned, run_index=1, location=self.location, trusted_path=path
            ).status, "unavailable")
            path.unlink()
            pinned_resolution = resolve_source(
                self.session, pinned, run_index=1, location=self.location, trusted_path=path
            )
            self.assertEqual(pinned_resolution.status, "unavailable")
            self.assertEqual(pinned_resolution.excerpt, "old line 8\nold line 9")

    def test_other_run_cannot_substitute_and_ambiguous_capture_is_unresolved(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.py"
            path.write_text(numbered_content("run one"))
            one = capture_source(
                self.session, SourceArtifact(), run_index=1, location=self.location,
                trusted_path=path, kind="pinned",
            )
            result = self.session.runs[1].result
            other_location = result.findings[0].locations[0]
            self.assertEqual(other_location, self.location)
            self.assertEqual(resolve_source(
                self.session, one, run_index=2, location=other_location, trusted_path=path
            ).status, "unverified")
            two = capture_source(
                self.session, one, run_index=1, location=self.location,
                trusted_path=path, kind="transient",
            )
            self.assertEqual(resolve_source(
                self.session, two, run_index=1, location=self.location, trusted_path=path
            ).status, "unverified")

    def test_artifact_cannot_attach_to_a_different_session(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.py"
            path.write_text(numbered_content("source"))
            artifact = capture_source(
                self.session, SourceArtifact(), run_index=1, location=self.location,
                trusted_path=path, kind="pinned",
            )
            changed_session_data = self.session.model_dump(mode="json")
            changed_session_data["runs"][0]["result"]["summary"] = "Different report."
            other_session = SessionResult.model_validate(changed_session_data)
            self.assertEqual(resolve_source(
                other_session, artifact, run_index=1, location=self.location, trusted_path=path
            ).status, "unverified")
            with self.assertRaises(ValueError):
                capture_source(
                    other_session, artifact, run_index=1, location=self.location,
                    trusted_path=path, kind="pinned",
                )

    def test_reloaded_captures_resolve_both_report_formats(self):
        from source_artifact import source_resolver_for_run

        from exp_codex_app_server.html_report import render_html
        from exp_codex_app_server.markdown_report import render_markdown

        for keep in (False, True):
            for change in ("unchanged", "insert", "delete_working", "delete_snapshot"):
                with self.subTest(keep=keep, change=change), tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    base, head = self.session.runs[0].result.findings[0].locations
                    snapshot, working = root / "snapshot", root / "working"
                    snapshot.write_text(numbered_content("base"))
                    working.write_text(numbered_content("head"))
                    artifact = capture_source(self.session, SourceArtifact(), run_index=1, location=base, trusted_path=snapshot, kind="pinned", keep_excerpt=keep)
                    artifact = capture_source(self.session, artifact, run_index=1, location=head, trusted_path=working, kind="transient", keep_excerpt=keep)
                    artifact = SourceArtifact.from_json(artifact.to_json())
                    session = SessionResult.model_validate_json(self.session.model_dump_json())
                    if change == "insert": working.write_text("inserted\n" + numbered_content("head"))
                    if change == "delete_working": working.unlink()
                    if change == "delete_snapshot": snapshot.unlink()
                    resolve = source_resolver_for_run(session, artifact, run_index=1, trusted_paths=[(base, snapshot), (head, working)])
                    for render in (render_html, render_markdown):
                        report = render(session.runs[0].result, resolve)
                        self.assertIn("Pinned · " + ("unavailable" if change == "delete_snapshot" else "resolved"), report)
                        self.assertIn("Transient · " + ({"insert": "stale", "delete_working": "unavailable"}.get(change, "resolved")), report)
                        self.assertEqual("head line 12" in report, change not in ("insert", "delete_working") or keep)
                        self.assertEqual("base line 8" in report, change != "delete_snapshot" or keep)

    def test_unknown_run_or_uncited_location_is_unresolved(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.py"
            path.write_text("content\n")
            artifact = capture_source(
                self.session, SourceArtifact(), run_index=1, location=self.location,
                trusted_path=path, kind="transient",
            )
            self.assertEqual(resolve_source(
                self.session, artifact, run_index=8, location=self.location, trusted_path=path
            ).status, "unverified")
            unknown = SourceLocation(path="outside.py", side="head", start_line=1, end_line=1)
            self.assertEqual(resolve_source(
                self.session, artifact, run_index=1, location=unknown, trusted_path=path
            ).status, "unverified")
            with self.assertRaises(ValueError):
                capture_source(
                    self.session, artifact, run_index=1, location=unknown,
                    trusted_path=path, kind="pinned",
                )

    def test_artifact_paths_are_never_read_implicitly(self):
        path = "/a/path/that/does/not/exist.py"
        payload = {
            "version": 1,
            "captures": [{
                "run_index": 1,
                "location": self.location.model_dump(mode="json"),
                "digest": "0" * 64,
                "kind": "pinned",
                "saved_excerpt": None,
                "path": path,
            }],
        }
        with self.assertRaises(Exception):
            SourceArtifact.from_json(json.dumps(payload))


if __name__ == "__main__":
    unittest.main()

"""Focused behavior checks for the retained TOML reviewer experiment."""

import asyncio
import tempfile
import unittest
from pathlib import Path

from pyproject_reviewer import PyprojectReviewRequest, review_pyproject


class PyprojectReviewerTests(unittest.TestCase):
    def run_review(self, target: Path, *, scope="repository", guidance=""):
        activity = []

        async def observe(message):
            activity.append(message)

        result = asyncio.run(review_pyproject(
            PyprojectReviewRequest(
                repo_path=target,
                lenses=("toml-syntax",),
                scope=scope,
                guidance=guidance,
            ),
            observe,
        ))
        return result, activity

    def test_invalid_and_valid_toml_are_successful_review_outcomes(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            path = target / "pyproject.toml"
            path.write_text("[project]\nname = invalid\n", encoding="utf-8")
            invalid, activity = self.run_review(target)
            self.assertEqual(len(invalid.findings), 1)
            self.assertEqual(invalid.findings[0].reviewers, ["TOML syntax"])
            self.assertIn("Invalid value", invalid.findings[0].evidence)
            self.assertEqual(activity, ["Checking pyproject.toml syntax"])

            path.write_text('[project]\nname = "fixed"\n', encoding="utf-8")
            valid, _ = self.run_review(target)
            self.assertEqual(valid.findings, [])

    def test_invalid_inputs_do_not_claim_a_completed_check(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            path = target / "pyproject.toml"

            with self.assertRaises(FileNotFoundError):
                self.run_review(target)
            path.write_bytes(b"\xff")
            with self.assertRaisesRegex(ValueError, "UTF-8"):
                self.run_review(target)
            path.write_text("[project]\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "repository scope"):
                self.run_review(target, scope="current_changes")
            with self.assertRaisesRegex(ValueError, "free-text guidance"):
                self.run_review(target, guidance="Check dependencies")
            path.rename(target / "other.toml")
            path.symlink_to(target / "other.toml")
            with self.assertRaisesRegex(ValueError, "regular file"):
                self.run_review(target)


if __name__ == "__main__":
    unittest.main()

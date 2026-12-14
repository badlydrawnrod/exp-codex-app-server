"""Round-trip fixtures for the standalone review result contract."""

import json
import unittest

from pydantic import ValidationError

from exp_codex_app_server.review_contract import ReviewResult

EMPTY_REVIEW = {"summary": "No findings.", "reviewer_summaries": [], "findings": []}

TWO_LENS_REVIEW = {
    "summary": "Two lenses found one issue.",
    "reviewer_summaries": [
        {"reviewer": "Grug", "summary": "The change adds a costly loop."},
        {"reviewer": "Skeptic", "summary": "The loop is unbounded."},
    ],
    "findings": [
        {
            "title": "Repeated full scan",
            "severity": "medium",
            "description": "The new loop scans every record for each request.",
            "recommendation": "Index records before serving requests.",
            "reviewers": ["Grug", "Skeptic"],
            "locations": [
                {"path": "src/records.py", "side": "base", "start_line": 8, "end_line": 9},
                {"path": "src/records.py", "side": "head", "start_line": 12, "end_line": 15},
            ],
            "evidence": None,
            "impact": "Request latency grows with both requests and records.",
            "confidence": "established",
        }
    ],
}


class ReviewContractTests(unittest.TestCase):
    def test_empty_review_round_trips(self):
        self.assert_round_trip(EMPTY_REVIEW)

    def test_two_lens_review_round_trips(self):
        self.assert_round_trip(TWO_LENS_REVIEW)

    def test_nullable_fields_must_still_be_present(self):
        finding = TWO_LENS_REVIEW["findings"][0]
        location = {**finding["locations"][1], "start_line": None, "end_line": None}
        sparse = {**finding, "locations": [location], "impact": None, "confidence": None}
        review = {**TWO_LENS_REVIEW, "findings": [sparse]}
        self.assert_round_trip(review)

        del sparse["evidence"]
        with self.assertRaises(ValidationError):
            ReviewResult.model_validate_json(json.dumps(review))

    def assert_round_trip(self, fixture):
        result = ReviewResult.model_validate_json(json.dumps(fixture))
        self.assertEqual(json.loads(result.model_dump_json()), fixture)

    def test_malformed_review_data_is_rejected(self):
        finding = TWO_LENS_REVIEW["findings"][0]
        invalid = [
            {**EMPTY_REVIEW, "unexpected": True},
            {**EMPTY_REVIEW, "findings": [{"title": "Incomplete"}]},
            {**TWO_LENS_REVIEW, "findings": [{**finding, "severity": "urgent"}]},
        ]
        for fixture in invalid:
            with self.subTest(fixture=fixture), self.assertRaises(ValidationError):
                ReviewResult.model_validate_json(json.dumps(fixture))
        with self.assertRaises(ValidationError):
            ReviewResult.model_validate_json('{"summary":')

    def test_session_envelope_is_not_a_review_result(self):
        run = {
            "reviewers": ["grug-review", "skeptic-review"],
            "status": "completed",
            "result": TWO_LENS_REVIEW,
            "error": None,
        }
        session = {"mode": "together", "status": "completed", "runs": [run]}
        with self.assertRaises(ValidationError):
            ReviewResult.model_validate_json(json.dumps(session))

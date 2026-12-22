"""Shared result payload fixtures for retained experiments."""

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

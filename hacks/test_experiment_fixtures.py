"""Shared controlled-review fixtures for retained experiments."""

from __future__ import annotations

import asyncio
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

from test_review_contract import TWO_LENS_REVIEW

from exp_codex_app_server.review_contract import ReviewResult
from exp_codex_app_server.review_session import SessionResult

ROOT = Path(__file__).resolve().parents[1]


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


async def _ignore_activity(_message: str) -> None:
    pass


def controlled_session(reviewer, mode="together") -> SessionResult:
    reviewers = ["grug-review", "skeptic-review"]
    groups = [reviewers] if mode == "together" else [[item] for item in reviewers]
    runs = []
    for group in groups:
        request = SimpleNamespace(
            repo_path=ROOT,
            lenses=tuple(group),
            scope="current_changes",
            guidance="Focus on regressions",
        )
        try:
            result = asyncio.run(reviewer(request, _ignore_activity))
        except Exception as error:
            runs.append({
                "reviewers": group,
                "status": "failed",
                "result": None,
                "error": str(error),
            })
        else:
            runs.append({
                "reviewers": group,
                "status": "completed",
                "result": result.model_dump(mode="json"),
                "error": None,
            })
    completed = sum(run["status"] == "completed" for run in runs)
    status = "failed" if completed == 0 else "completed" if completed == len(runs) else "partial"
    return SessionResult.model_validate({"mode": mode, "status": status, "runs": runs})


def numbered_source() -> str:
    return "".join(f"source line {line}\n" for line in range(1, 21))

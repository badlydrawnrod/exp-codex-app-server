"""Shared structured result contract for the bundled review workflow."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class ReviewModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SourceLocation(ReviewModel):
    path: str
    side: Literal["base", "head"]
    start_line: int | None
    end_line: int | None


Severity = Literal["info", "low", "medium", "high"]


class Finding(ReviewModel):
    title: str
    severity: Severity
    description: str
    recommendation: str
    reviewers: list[str]
    locations: list[SourceLocation]
    evidence: str | None
    impact: str | None
    confidence: Literal["established", "suspected"] | None


class ReviewerSummary(ReviewModel):
    reviewer: str
    summary: str


class ReviewResult(ReviewModel):
    summary: str
    reviewer_summaries: list[ReviewerSummary]
    findings: list[Finding]


review_schema = ReviewResult.model_json_schema()

"""Shared review session outcomes and validation."""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from .review_contract import (
    ResolvedScope,
    ReviewModel,
    ReviewRequest,
    ReviewResult,
    Strategy,
)

type ExecutionMode = Literal["together", "separate"]
type SessionStatus = Literal["completed", "partial", "failed"]
type CoverageStatus = Literal[
    "not_applicable", "succeeded", "failed", "not_attempted"
]
type Applicability = Literal["applicable", "not_applicable"]
type OutcomeStatus = Literal["completed", "failed"]


class ReviewerApplicability(ReviewModel):
    reviewer: str = Field(min_length=1)
    status: Applicability
    reason: str | None = None


class ReviewerCoverage(ReviewModel):
    """Per-requested-reviewer coverage, retained even for joint execution."""

    reviewer: str = Field(min_length=1)
    runner: str = Field(min_length=1)
    status: CoverageStatus
    reason: str | None = None


class ReviewRunOutcome(ReviewModel):
    """One runner attempt with the shared successful-result shape."""

    runner: str = Field(min_length=1)
    strategy: Strategy
    reviewers: tuple[str, ...] = Field(min_length=1)
    status: OutcomeStatus
    result: ReviewResult | None = None
    error: str | None = None
    context_id: str | None = None

    @model_validator(mode="after")
    def validate_outcome(self) -> Self:
        if len(set(self.reviewers)) != len(self.reviewers):
            raise ValueError("A run cannot list a reviewer more than once")
        if self.status == "completed" and (
            self.result is None or self.error is not None
        ):
            raise ValueError("A completed run requires a result and no error")
        if self.status == "failed" and (
            self.result is not None or not self.error
        ):
            raise ValueError("A failed run requires an error and no result")
        if self.result is not None:
            reviewers = set(self.reviewers)
            attributed = {
                summary.reviewer for summary in self.result.reviewer_summaries
            }
            attributed.update(
                reviewer
                for finding in self.result.findings
                for reviewer in finding.reviewers
            )
            unexpected = sorted(attributed - reviewers)
            if unexpected:
                raise ValueError(
                    "Run result attribution includes reviewers outside the run: "
                    + ", ".join(unexpected)
                )
        return self


class ReviewSession(ReviewModel):
    """Versioned saved intent, resolved sources, coverage and run outcomes."""

    format: Literal["exp-codex-review-session"] = "exp-codex-review-session"
    schema_version: Literal[1] = 1
    request: ReviewRequest
    resolved_scope: ResolvedScope
    applicability: tuple[ReviewerApplicability, ...]
    coverage: tuple[ReviewerCoverage, ...]
    runs: tuple[ReviewRunOutcome, ...]
    status: SessionStatus

    @model_validator(mode="after")
    def validate_session(self) -> Self:
        if self.resolved_scope.request != self.request.scope:
            raise ValueError("Resolved scope must retain the requested scope")
        requested = tuple(item.reviewer for item in self.request.reviewers)
        covered = tuple(item.reviewer for item in self.coverage)
        applicable = tuple(item.reviewer for item in self.applicability)
        if covered != requested or applicable != requested:
            raise ValueError("Applicability and coverage must preserve reviewer request order")
        if len(set(requested)) != len(requested):
            raise ValueError("Requested reviewers must be unique")
        if any(
            (app.status == "not_applicable") != (cov.status == "not_applicable")
            for app, cov in zip(self.applicability, self.coverage, strict=True)
        ):
            raise ValueError("Coverage must preserve reviewer applicability")
        requested_runners = {
            item.reviewer: tuple(
                runner
                for runner in (self.request.runner, item.runner)
                if runner is not None
            )
            for item in self.request.reviewers
        }
        coverage_by_reviewer = {item.reviewer: item for item in self.coverage}
        for item in self.coverage:
            explicit_runners = requested_runners[item.reviewer]
            if any(item.runner != runner for runner in explicit_runners):
                raise ValueError(
                    f"Coverage runner disagrees with requested runner for {item.reviewer}"
                )

        run_outcomes: dict[str, list[ReviewRunOutcome]] = {}
        for run in self.runs:
            for reviewer in run.reviewers:
                coverage = coverage_by_reviewer.get(reviewer)
                if coverage is None:
                    raise ValueError(
                        f"Run includes reviewer outside the request: {reviewer}"
                    )
                if coverage.runner != run.runner:
                    raise ValueError(
                        f"Run runner disagrees with coverage for {reviewer}"
                    )
                if coverage.status not in {"succeeded", "failed"}:
                    raise ValueError(
                        f"Run exists for reviewer without attempted coverage: {reviewer}"
                    )
                run_outcomes.setdefault(reviewer, []).append(run)
        for item in self.coverage:
            outcomes = run_outcomes.get(item.reviewer, [])
            if item.status in {"not_applicable", "not_attempted"}:
                if outcomes:
                    raise ValueError("Unattempted coverage cannot have a runner outcome")
                continue
            if len(outcomes) != 1:
                raise ValueError(
                    f"Attempted coverage requires exactly one run for {item.reviewer}"
                )
            expected_status = "completed" if item.status == "succeeded" else "failed"
            if outcomes[0].status != expected_status:
                raise ValueError(
                    f"Coverage status disagrees with run outcome for {item.reviewer}"
                )
        has_success = any(item.status == "succeeded" for item in self.coverage)
        has_incomplete = any(
            item.status in {"failed", "not_attempted"} for item in self.coverage
        )
        if has_incomplete:
            expected: SessionStatus = "partial" if has_success else "failed"
        else:
            expected = "completed"
        if self.status != expected:
            raise ValueError("Session status disagrees with reviewer coverage")
        return self


class CompletedRun(ReviewModel):
    reviewers: list[str] = Field(min_length=1)
    status: Literal["completed"]
    result: ReviewResult
    error: None


class FailedRun(ReviewModel):
    reviewers: list[str] = Field(min_length=1)
    status: Literal["failed"]
    result: None
    error: str


type Run = Annotated[CompletedRun | FailedRun, Field(discriminator="status")]


def session_status(runs: list[Run]) -> SessionStatus:
    completed = sum(run.status == "completed" for run in runs)
    if not completed:
        return "failed"
    return "completed" if completed == len(runs) else "partial"


class SessionResult(ReviewModel):
    mode: ExecutionMode
    status: SessionStatus
    runs: list[Run] = Field(min_length=1)

    @model_validator(mode="after")
    def check_runs(self) -> Self:
        if self.mode == "together" and len(self.runs) != 1:
            raise ValueError("Together mode requires one shared run")
        if self.mode == "separate" and any(len(run.reviewers) != 1 for run in self.runs):
            raise ValueError("Separate mode requires one lens per run")
        lenses = [lens for run in self.runs for lens in run.reviewers]
        if any(not lens.strip() for lens in lenses) or len(set(lenses)) != len(lenses):
            raise ValueError("Expected distinct, non-empty lens names")
        if self.status != session_status(self.runs):
            raise ValueError("Session status disagrees with run outcomes")
        return self

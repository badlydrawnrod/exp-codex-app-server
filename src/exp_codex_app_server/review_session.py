"""Validate the session JSON produced by the thread experiment."""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from .review_contract import ReviewModel, ReviewResult

type ExecutionMode = Literal["together", "separate"]
type SessionStatus = Literal["completed", "partial", "failed"]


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

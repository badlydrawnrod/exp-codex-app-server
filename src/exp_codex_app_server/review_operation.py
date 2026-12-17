"""Run one review with a caller-supplied reviewer."""

from collections.abc import Awaitable, Callable, Sequence
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, DirectoryPath, Field

from .review_contract import ReviewResult

type ReviewScope = Literal["repository", "current_changes"]


class RunnerReviewRequest(BaseModel, frozen=True, extra="forbid"):
    repo_path: DirectoryPath
    lenses: tuple[str, ...] = Field(min_length=1)
    scope: ReviewScope
    guidance: str


type ActivityCallback = Callable[[str], Awaitable[None]]
type Reviewer = Callable[[RunnerReviewRequest, ActivityCallback], Awaitable[ReviewResult]]


class ReviewInterrupted(Exception):
    """The reviewer reported an interruption without a result."""


async def _ignore_activity(message: str) -> None:
    pass


async def run_review(
    reviewer: Reviewer,
    *,
    repo_path: Path,
    lenses: Sequence[str],
    scope: ReviewScope = "repository",
    guidance: str = "",
    on_activity: ActivityCallback = _ignore_activity,
) -> ReviewResult:
    """Await the result or cancel the task. Activity messages are for display."""
    if isinstance(lenses, str):
        raise TypeError("Pass lens names as a list or tuple, even for a single lens")
    request = RunnerReviewRequest(
        repo_path=repo_path.expanduser().resolve(),
        lenses=tuple(dict.fromkeys(lenses)),
        scope=scope,
        guidance=guidance,
    )
    return await reviewer(request, on_activity)

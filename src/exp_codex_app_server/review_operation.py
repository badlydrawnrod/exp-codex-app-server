"""Run one review with a caller-supplied reviewer."""

from collections.abc import Awaitable, Callable, Sequence
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, DirectoryPath, Field

from .review_contract import ReviewResult

type ReviewScope = Literal["repository", "current_changes"]


class ReviewRequest(BaseModel, frozen=True, extra="forbid"):
    repo_path: DirectoryPath
    lenses: tuple[str, ...] = Field(min_length=1)
    scope: ReviewScope
    guidance: str


type Reviewer = Callable[[ReviewRequest], Awaitable[ReviewResult]]


async def run_review(
    reviewer: Reviewer,
    *,
    repo_path: Path,
    lenses: Sequence[str],
    scope: ReviewScope = "repository",
    guidance: str = "",
) -> ReviewResult:
    """Prepare one request. Reviewers return a validated result or raise."""
    if isinstance(lenses, str):
        raise TypeError("Pass lens names as a list or tuple, even for a single lens")
    request = ReviewRequest(
        repo_path=repo_path.expanduser().resolve(),
        lenses=tuple(dict.fromkeys(lenses)),
        scope=scope,
        guidance=guidance,
    )
    return await reviewer(request)

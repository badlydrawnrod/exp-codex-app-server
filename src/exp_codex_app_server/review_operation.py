"""Run one review with a caller-supplied reviewer."""

from collections.abc import Awaitable, Callable, Sequence
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, DirectoryPath, Field

from .review_contract import (
    ResolvedScope,
    ResolvedSource,
    ReviewResult,
    RunnerOption,
    ScopeRequest,
)

type ReviewScope = Literal["repository", "current_changes"]


class RunnerReviewRequest(BaseModel, frozen=True, extra="forbid"):
    repo_path: DirectoryPath
    reviewers: tuple[str, ...] = Field(min_length=1)
    resolved_scope: ResolvedScope
    options: tuple[RunnerOption, ...] = ()
    guidance: str = ""
    context_id: str = Field(min_length=1)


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
        reviewers=tuple(dict.fromkeys(lenses)),
        resolved_scope=ResolvedScope(
            request=ScopeRequest(kind="repository" if scope == "repository" else "changes"),
            head=ResolvedSource(side="head", kind="working_tree"),
        ),
        guidance=guidance,
        context_id=uuid4().hex,
    )
    return await reviewer(request, on_activity)

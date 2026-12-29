"""Execute preflighted runner groups and assemble an ordered review session."""

import asyncio
import subprocess
import tempfile
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from uuid import uuid4

from .preflight import PreflightPlan, RunnerGroup
from .review_contract import ResolvedScope, ReviewRequest
from .review_operation import (
    ActivityCallback,
    Reviewer,
    ReviewInterrupted,
    RunnerReviewRequest,
)
from .review_session import (
    ReviewerApplicability,
    ReviewerCoverage,
    ReviewRunOutcome,
    ReviewSession,
    SessionStatus,
)

ContextIdFactory = Callable[[], str]
ProgressState = Literal["started", "activity", "completed", "failed", "interrupted"]


@dataclass(frozen=True)
class ProgressEvent:
    """Run-scoped progress for callers that want to display concurrency."""

    reviewers: tuple[str, ...]
    runner: str
    state: ProgressState
    message: str | None = None


ProgressCallback = Callable[[ProgressEvent], None]


async def _ignore_activity(_message: str) -> None:
    pass


def _ignore_progress(_event: ProgressEvent) -> None:
    pass


def _new_context_id() -> str:
    return uuid4().hex


@contextmanager
def selected_head_context(target: Path, scope: ResolvedScope) -> Iterator[Path]:
    """Expose a committed selected head in a temporary detached worktree."""
    head = scope.head
    if head is None or head.kind == "working_tree":
        yield target
        return
    if not head.revision:
        raise ValueError("A committed review context requires a resolved head revision")

    with tempfile.TemporaryDirectory(prefix="review-cli-context-") as temp_dir:
        worktree = Path(temp_dir) / "checkout"
        try:
            subprocess.run(
                ["git", "-C", str(target), "worktree", "add", "--detach", "--quiet", str(worktree), head.revision],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
        except subprocess.CalledProcessError as exc:
            detail = exc.stderr.strip() if exc.stderr else str(exc)
            raise RuntimeError(f"Cannot prepare selected head context: {detail}") from exc
        try:
            yield worktree
        finally:
            subprocess.run(
                ["git", "-C", str(target), "worktree", "remove", "--force", str(worktree)],
                check=False,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            subprocess.run(
                ["git", "-C", str(target), "worktree", "prune"],
                check=False,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )


async def orchestrate_session(
    request: ReviewRequest,
    resolved_scope: ResolvedScope,
    plan: PreflightPlan,
    *,
    runners: Mapping[str, Reviewer],
    context_directory: Path | None = None,
    on_activity: ActivityCallback = _ignore_activity,
    on_progress: ProgressCallback = _ignore_progress,
    context_id_factory: ContextIdFactory = _new_context_id,
) -> ReviewSession:
    """Run all groups according to their strategy and preserve request order."""
    if resolved_scope.request != request.scope:
        raise ValueError("Resolved scope does not match the requested scope")
    if tuple(item.reviewer for item in plan.reviewers) != tuple(
        item.reviewer for item in request.reviewers
    ):
        raise ValueError("Preflight plan does not preserve reviewer request order")
    missing_runners = [
        group.runner for group in plan.groups if group.reviewers and group.runner not in runners
    ]
    if missing_runners:
        raise ValueError(f"No runner implementation registered for {missing_runners[0]}")
    if context_directory is None and any(group.reviewers for group in plan.groups):
        with selected_head_context(Path(request.target), resolved_scope) as selected_context:
            return await orchestrate_session(
                request,
                resolved_scope,
                plan,
                runners=runners,
                context_directory=selected_context,
                on_activity=on_activity,
                on_progress=on_progress,
                context_id_factory=context_id_factory,
            )
    target = context_directory or Path(request.target)
    applicability = tuple(
        ReviewerApplicability(
            reviewer=item.reviewer,
            status="applicable" if item.applicable else "not_applicable",
            reason=item.reason,
        )
        for item in plan.reviewers
    )
    coverage_status = {
        item.reviewer: ("pending" if item.applicable else "not_applicable")
        for item in plan.reviewers
    }
    coverage_reason = {item.reviewer: item.reason for item in plan.reviewers}
    index_by_reviewer = {item.reviewer: item.request_index for item in plan.reviewers}
    run_outcomes: list[ReviewRunOutcome] = []

    async def invoke(
        group: RunnerGroup,
        reviewers: tuple[str, ...],
        context_id: str,
    ) -> ReviewRunOutcome:
        runner_options = tuple(
            option for option in group.options if option.runner in (None, group.runner)
        )
        on_progress(ProgressEvent(reviewers, group.runner, "started"))

        async def report_activity(message: str) -> None:
            await on_activity(message)
            on_progress(ProgressEvent(reviewers, group.runner, "activity", message))

        try:
            run_request = RunnerReviewRequest(
                repo_path=target,
                reviewers=reviewers,
                resolved_scope=resolved_scope,
                options=runner_options,
                context_id=context_id,
            )
            result = await runners[group.runner](run_request, report_activity)
            outcome = ReviewRunOutcome(
                runner=group.runner,
                strategy=group.strategy,
                reviewers=reviewers,
                status="completed",
                result=result,
                context_id=context_id,
            )
        except ReviewInterrupted:
            on_progress(ProgressEvent(reviewers, group.runner, "interrupted", "interrupted"))
            raise
        except Exception as exc:
            message = str(exc).strip() or type(exc).__name__
            outcome = ReviewRunOutcome(
                runner=group.runner,
                strategy=group.strategy,
                reviewers=reviewers,
                status="failed",
                error=message,
                context_id=context_id,
            )
        state: ProgressState = "completed" if outcome.status == "completed" else "failed"
        on_progress(ProgressEvent(reviewers, group.runner, state, outcome.error))
        return outcome

    for group in plan.groups:
        if not group.reviewers:
            continue
        if group.strategy == "independent":
            # gather preserves the request order of input items even when tasks finish
            # in another order. Every applicable reviewer gets a separate context ID.
            ids = [context_id_factory() for _ in group.reviewers]
            tasks = [
                asyncio.create_task(invoke(group, (reviewer,), context_id))
                for reviewer, context_id in zip(group.reviewers, ids, strict=True)
            ]
            try:
                gathered = await asyncio.gather(*tasks, return_exceptions=True)
            except ReviewInterrupted:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                raise
            except asyncio.CancelledError:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                raise
            outcomes: list[ReviewRunOutcome] = []
            for item in gathered:
                if isinstance(item, BaseException):
                    raise item
                outcomes.append(item)
            run_outcomes.extend(outcomes)
            for outcome in outcomes:
                coverage_status[outcome.reviewers[0]] = (
                    "succeeded" if outcome.status == "completed" else "failed"
                )
                if outcome.status == "failed":
                    coverage_reason[outcome.reviewers[0]] = outcome.error
        elif group.strategy == "sequential":
            shared_id = context_id_factory() if group.supports_shared_context else None
            stopped = False
            for reviewer in group.reviewers:
                if stopped:
                    coverage_status[reviewer] = "not_attempted"
                    coverage_reason[reviewer] = "Earlier sequential run failed"
                    continue
                context_id = shared_id or context_id_factory()
                outcome = await invoke(group, (reviewer,), context_id)
                run_outcomes.append(outcome)
                if outcome.status == "completed":
                    coverage_status[reviewer] = "succeeded"
                else:
                    coverage_status[reviewer] = "failed"
                    coverage_reason[reviewer] = outcome.error
                    stopped = True
        else:  # joint
            context_id = context_id_factory()
            outcome = await invoke(group, group.reviewers, context_id)
            run_outcomes.append(outcome)
            for reviewer in group.reviewers:
                coverage_status[reviewer] = (
                    "succeeded" if outcome.status == "completed" else "failed"
                )
                if outcome.status == "failed":
                    coverage_reason[reviewer] = outcome.error

    coverage = tuple(
        ReviewerCoverage(
            reviewer=item.reviewer,
            runner=item.runner,
            status=coverage_status[item.reviewer],
            reason=coverage_reason[item.reviewer],
        )
        for item in plan.reviewers
    )
    run_outcomes.sort(key=lambda item: min(index_by_reviewer[name] for name in item.reviewers))
    status = session_status_from_coverage(coverage)
    return ReviewSession(
        request=request,
        resolved_scope=resolved_scope,
        applicability=applicability,
        coverage=coverage,
        runs=tuple(run_outcomes),
        status=status,
    )


def session_status_from_coverage(coverage: tuple[ReviewerCoverage, ...]) -> SessionStatus:
    """Derive the session status, including a successful all-not-applicable run."""
    incomplete = any(item.status in {"failed", "not_attempted"} for item in coverage)
    if not incomplete:
        return "completed"
    return "partial" if any(item.status == "succeeded" for item in coverage) else "failed"

"""Round-trip checks for the provider-independent session contract."""

import pytest
from pydantic import ValidationError

from exp_codex_app_server.review_contract import (
    Finding,
    ResolvedScope,
    ResolvedSource,
    ReviewRequest,
    ReviewResult,
    ReviewerRequest,
    ScopeRequest,
    StrategyRequest,
)
from exp_codex_app_server.review_session import (
    ReviewRunOutcome,
    ReviewSession,
    ReviewerApplicability,
    ReviewerCoverage,
)


def session_example() -> ReviewSession:
    request = ReviewRequest(
        target="/work/project",
        scope=ScopeRequest(kind="pull_request", pull_request=42, paths=("src/",)),
        reviewers=(
            ReviewerRequest(reviewer="grug", runner="codex"),
            ReviewerRequest(reviewer="toml-check", runner="lint"),
            ReviewerRequest(reviewer="skeptic", runner="codex"),
        ),
        strategies=(
            StrategyRequest(runner="codex", strategy="independent"),
            StrategyRequest(runner="lint", strategy="independent"),
        ),
    )
    result = ReviewResult(
        summary="One issue found.",
        reviewer_summaries=[],
        findings=[Finding(
            title="Unsafe path handling",
            severity="high",
            description="A path escapes the root.",
            recommendation="Resolve and contain the path.",
            reviewers=["grug"],
            locations=[],
            evidence=None,
            impact=None,
            confidence="established",
        )],
    )
    return ReviewSession(
        request=request,
        resolved_scope=ResolvedScope(
            request=request.scope,
            base=ResolvedSource(
                side="base",
                kind="pull_request",
                revision="abc123",
                provider="github",
                identity="owner/repo#42",
            ),
            head=ResolvedSource(
                side="head",
                kind="pull_request",
                revision="def456",
                provider="github",
                identity="owner/repo#42",
            ),
            diff="diff --git a/src/a.py b/src/a.py",
        ),
        applicability=(
            ReviewerApplicability(reviewer="grug", status="applicable"),
            ReviewerApplicability(reviewer="toml-check", status="not_applicable", reason="No TOML changes."),
            ReviewerApplicability(reviewer="skeptic", status="applicable"),
        ),
        coverage=(
            ReviewerCoverage(reviewer="grug", runner="codex", status="succeeded"),
            ReviewerCoverage(reviewer="toml-check", runner="lint", status="not_applicable"),
            ReviewerCoverage(reviewer="skeptic", runner="codex", status="failed", reason="Runner failed."),
        ),
        runs=(
            ReviewRunOutcome(
                runner="codex",
                strategy="independent",
                reviewers=("grug",),
                status="completed",
                result=result,
                context_id="codex-thread-1",
            ),
            ReviewRunOutcome(
                runner="codex",
                strategy="independent",
                reviewers=("skeptic",),
                status="failed",
                error="Runner failed.",
            ),
        ),
        status="partial",
    )


def test_session_round_trips_intent_coverage_failures_and_resolved_sources() -> None:
    before = session_example()

    after = ReviewSession.model_validate_json(before.model_dump_json())

    assert after == before
    assert [review.reviewer for review in after.request.reviewers] == [
        "grug", "toml-check", "skeptic"
    ]
    assert [coverage.status for coverage in after.coverage] == [
        "succeeded", "not_applicable", "failed"
    ]
    assert after.resolved_scope.head.revision == "def456"
    assert after.runs[1].error == "Runner failed."
    assert after.runs[0].result.findings[0].reviewers == ["grug"]


def test_session_rejects_coverage_that_reorders_requested_reviewers() -> None:
    session = session_example()
    wrong_coverage = tuple(reversed(session.coverage))

    with pytest.raises(ValidationError, match="preserve reviewer request order"):
        ReviewSession.model_validate(
            session.model_copy(update={"coverage": wrong_coverage}).model_dump()
        )


def test_run_outcome_rejects_success_without_a_result() -> None:
    with pytest.raises(ValidationError, match="requires a result"):
        ReviewRunOutcome(
            runner="codex",
            strategy="independent",
            reviewers=("grug",),
            status="completed",
        )

"""Select findings for display while retaining the original run outcomes."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import get_args

from .review_contract import Finding, ReviewResult, Severity
from .review_session import ReviewSession, SessionResult
from .review_source import Resolver, unverified


@dataclass(frozen=True)
class ReportSection:
    heading: str
    review: ReviewResult | None
    note: str
    findings: tuple[Finding, ...]


def select_findings(review: ReviewResult, severity: Severity | None) -> tuple[Finding, ...]:
    """Keep matching findings in order without changing the supplied review."""
    validate_severity(severity)
    return tuple(f for f in review.findings if severity is None or f.severity == severity)


def validate_severity(severity: Severity | None) -> None:
    if severity is not None and severity not in get_args(Severity):
        raise ValueError(f"Unknown severity: {severity}")


def _section(heading: str, review: ReviewResult, severity: Severity | None) -> ReportSection:
    findings = select_findings(review, severity)
    note = ""
    if severity is not None:
        note = f"Severity filter · {severity} · Showing {len(findings)} of {len(review.findings)}."
        if review.findings and not findings:
            note += " No findings match the filter."
    if not review.findings:
        note = f"{note} No findings.".strip()
    return ReportSection(heading, review, note, findings)


def report_title(source: ReviewResult | SessionResult | ReviewSession) -> str:
    if isinstance(source, ReviewSession):
        return f"Review session · {source.status}"
    if isinstance(source, SessionResult):
        return f"Review session · {source.status} · {source.mode}"
    return "Review report"


def session_details(source: ReviewSession) -> tuple[tuple[str, str], ...]:
    """Describe requested and resolved review context for saved reports."""
    scope = source.request.scope
    details: list[tuple[str, str]] = [
        ("Target", source.request.target),
        ("Requested scope", scope.kind),
    ]
    if scope.paths:
        details.append(("Paths", ", ".join(scope.paths)))
    if scope.base_ref:
        details.append(("Requested base", scope.base_ref))
    if scope.head_ref:
        details.append(("Requested head", scope.head_ref))
    if scope.pull_request is not None:
        details.append(("Pull request", str(scope.pull_request)))
    if source.request.runner:
        details.append(("Default runner", source.request.runner))
    if source.request.strategies:
        details.append((
            "Strategies",
            ", ".join(f"{item.runner}={item.strategy}" for item in source.request.strategies),
        ))
    if source.request.options:
        details.append((
            "Options",
            ", ".join(
                f"{option.runner + ':' if option.runner else ''}{option.name}={option.value}"
                for option in source.request.options
            ),
        ))
    for side, resolved in (("base", source.resolved_scope.base), ("head", source.resolved_scope.head)):
        if resolved is None:
            continue
        identity = [resolved.kind]
        if resolved.reference:
            identity.append(f"ref {resolved.reference}")
        if resolved.revision:
            identity.append(f"revision {resolved.revision}")
        if resolved.provider:
            identity.append(f"provider {resolved.provider}")
        if resolved.identity:
            identity.append(resolved.identity)
        details.append((f"Resolved {side}", " · ".join(identity)))
    return tuple(details)


def report_sections(
    source: ReviewResult | SessionResult | ReviewSession,
    severity: Severity | None,
    resolve: Resolver,
) -> Iterator[ReportSection]:
    if isinstance(source, ReviewResult):
        yield _section("", source, severity)
        return
    # A capture belongs to one review. Two runs can cite identical coordinates.
    if resolve is not unverified:
        raise ValueError("A session cannot share one review's source resolver")
    for index, run in enumerate(source.runs, 1):
        if isinstance(source, ReviewSession):
            heading = (
                f"Run {index} · {run.runner} · {run.strategy} · "
                f"{', '.join(run.reviewers)} · {run.status}"
            )
        else:
            heading = f"Run {index} · {', '.join(run.reviewers)} · {run.status}"
        if run.status == "failed":
            yield ReportSection(heading, None, run.error or "No error details supplied.", ())
        else:
            yield _section(heading, run.result, severity)

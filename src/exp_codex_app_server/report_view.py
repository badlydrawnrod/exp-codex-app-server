"""Select findings for display while retaining the original run outcomes."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import get_args

from .review_contract import Finding, ReviewResult, Severity
from .review_session import SessionResult
from .review_source import Resolver, unverified


@dataclass(frozen=True)
class ReportSection:
    heading: str
    review: ReviewResult | None
    note: str
    findings: tuple[Finding, ...]


def select_findings(review: ReviewResult, severity: Severity | None) -> tuple[Finding, ...]:
    """Keep matching findings in order without changing the supplied review."""
    if severity is not None and severity not in get_args(Severity):
        raise ValueError(f"Unknown severity: {severity}")
    return tuple(f for f in review.findings if severity is None or f.severity == severity)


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


def report_title(source: ReviewResult | SessionResult) -> str:
    if isinstance(source, SessionResult):
        return f"Review session · {source.status} · {source.mode}"
    return "Review report"


def report_sections(
    source: ReviewResult | SessionResult, severity: Severity | None, resolve: Resolver
) -> Iterator[ReportSection]:
    if isinstance(source, ReviewResult):
        yield _section("", source, severity)
        return
    # A capture belongs to one review. Two runs can cite identical coordinates.
    if resolve is not unverified:
        raise ValueError("A session cannot share one review's source resolver")
    for index, run in enumerate(source.runs, 1):
        heading = f"Run {index} · {', '.join(run.reviewers)} · {run.status}"
        if run.status == "failed":
            yield ReportSection(heading, None, run.error or "No error details supplied.", ())
        else:
            yield _section(heading, run.result, severity)

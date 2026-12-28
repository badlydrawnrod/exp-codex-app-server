"""Render saved findings as Markdown, treating review text as literal prose."""

import re
from html import escape

from pygments.lexers import get_lexer_for_filename
from pygments.util import ClassNotFound

from .report_view import (
    report_sections,
    report_title,
    session_details,
    validate_severity,
)
from .review_contract import Finding, ReviewResult, Severity, SourceLocation
from .review_session import ReviewSession, SessionResult
from .review_source import Resolver, location_label, unverified


def _prose(value: str) -> str:
    """Quote inline markup and block markers while keeping paths readable."""
    text = escape(value, quote=False)
    text = re.sub(r"([\\`*_\[\]~|])", r"\\\1", text)
    return "  \n".join(
        re.sub(r"^(\s*\d*)([#=+.)-])", r"\1\\\2", line)
        for line in text.splitlines()
    )


def _code_block(value: str, path: str) -> str:
    """Fence arbitrary source text, including text containing backticks."""
    runs = re.findall(r"`+", value)
    fence = "`" * max(3, max(map(len, runs), default=0) + 1)
    try:
        lexer = get_lexer_for_filename(path)
    except ClassNotFound:
        language = ""
    else:
        language = lexer.aliases[0] if lexer.aliases else ""
    return f"{fence}{language}\n{value}\n{fence}"


def _location(location: SourceLocation, resolve: Resolver) -> str:
    if location.context is not None:
        context = location.context
        if context.status == "captured":
            label = f"Captured source context · lines {context.first_line}–{context.last_line}"
            if context.revision:
                label += f" · revision {context.revision}"
            elif not context.identity_known:
                label += " · source identity unknown"
            excerpt = context.excerpt
        else:
            label = "Unavailable source context"
            if not context.identity_known:
                label += " · source identity unknown"
            elif context.revision:
                label += f" · revision {context.revision}"
            excerpt = None
        text = f"**{_prose(location_label(location))}** · {_prose(label)}"
        if excerpt is not None:
            text += "\n\n" + _code_block(excerpt, location.path)
        return text
    result = resolve(location)
    text = f"**{_prose(location_label(location))}** · {_prose(result.label)}"
    if result.excerpt is not None:
        text += "\n\n" + _code_block(result.excerpt, location.path)
    return text


def _finding(index: int, finding: Finding, resolve: Resolver, level: str) -> str:
    reviewers = _prose(", ".join(finding.reviewers)) or "Unattributed"
    parts = [
        f"{level} Finding {index} · {_prose(finding.title)}",
        f"**{finding.severity.capitalize()}** · {reviewers}",
        _prose(finding.description),
    ]
    for label, value in (
        ("Evidence", finding.evidence),
        ("Confidence", finding.confidence),
        ("Impact", finding.impact),
        ("Recommendation", finding.recommendation),
    ):
        if value is not None:
            parts.append(f"**{label}**\n\n{_prose(value)}")
    if finding.locations:
        parts.append(f"{level}# Locations")
        parts.extend(_location(location, resolve) for location in finding.locations)
    return "\n\n".join(parts)


def render_markdown(
    review: ReviewResult | SessionResult | ReviewSession,
    resolve: Resolver = unverified,
    *,
    severity: Severity | None = None,
) -> str:
    """Render findings in input order using only the supplied evidence."""
    validate_severity(severity)
    parts = [f"# {report_title(review)}"]
    if isinstance(review, ReviewSession):
        parts.extend(
            f"**{_prose(label)}:** {_prose(value)}"
            for label, value in session_details(review)
        )
        parts.append("## Reviewer coverage")
        applicability = {item.reviewer: item for item in review.applicability}
        for item in review.coverage:
            app = applicability[item.reviewer]
            detail = f"{_prose(item.reviewer)} · {_prose(item.runner)} · {_prose(item.status)}"
            if app.status == "not_applicable":
                detail += " · not applicable"
            reason = item.reason or app.reason
            if reason:
                detail += f" · {_prose(reason)}"
            parts.append(f"- {detail}")
        if not review.coverage:
            parts.append("No reviewers were requested.")
        if not review.runs and any(item.status == "not_applicable" for item in review.coverage):
            parts.append("No runner execution was needed because the requested reviewers had no applicable input.")
    index = 0
    for section in report_sections(review, severity, resolve):
        if section.heading:
            parts.append(f"## {_prose(section.heading)}")
        if section.note:
            parts.append(_prose(section.note))
        if section.review is None:
            continue
        if isinstance(review, ReviewSession):
            original = len(section.review.findings)
            shown = len(section.findings)
            parts.append(f"Findings shown: {shown} of {original}.")
            if original == 0:
                parts.append("No findings: successful empty result.")
        if severity is not None:
            parts.append("**Original summaries (unfiltered)**")
        parts.append(_prose(section.review.summary))
        parts.extend(
            f"**{_prose(item.reviewer)}** · {_prose(item.summary)}"
            for item in section.review.reviewer_summaries
        )
        for finding in section.findings:
            index += 1
            parts.append(_finding(index, finding, resolve, "###" if section.heading else "##"))
    return "\n\n".join(parts) + "\n"

"""Render saved findings as Markdown, treating review text as literal prose."""

import re
from html import escape

from .review_contract import Finding, ReviewResult, SourceLocation
from .review_source import Resolver, location_label, unverified


def _prose(value: str) -> str:
    """Quote inline markup and block markers while keeping paths readable."""
    text = escape(value, quote=False)
    text = re.sub(r"([\\`*_\[\]~|])", r"\\\1", text)
    return "  \n".join(
        re.sub(r"^(\s*\d*)([#=+.)-])", r"\1\\\2", line)
        for line in text.splitlines()
    )


def _code_block(value: str) -> str:
    """Fence arbitrary source text, including text containing backticks."""
    runs = re.findall(r"`+", value)
    fence = "`" * max(3, max(map(len, runs), default=0) + 1)
    return f"{fence}\n{value}\n{fence}"


def _location(location: SourceLocation, resolve: Resolver) -> str:
    result = resolve(location)
    text = f"**{_prose(location_label(location))}** · {_prose(result.label)}"
    if result.excerpt is not None:
        text += "\n\n" + _code_block(result.excerpt)
    return text


def _finding(index: int, finding: Finding, resolve: Resolver) -> str:
    reviewers = _prose(", ".join(finding.reviewers)) or "Unattributed"
    parts = [
        f"## Finding {index} · {_prose(finding.title)}",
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
        parts.append("### Locations")
        parts.extend(_location(location, resolve) for location in finding.locations)
    return "\n\n".join(parts)


def render_markdown(review: ReviewResult, resolve: Resolver = unverified) -> str:
    """Render findings in input order using only the supplied evidence."""
    sections = ["# Review report", _prose(review.summary)]
    sections.extend(
        f"**{_prose(item.reviewer)}** · {_prose(item.summary)}"
        for item in review.reviewer_summaries
    )
    if not review.findings:
        sections.append("No findings.")
    sections.extend(
        _finding(index, finding, resolve)
        for index, finding in enumerate(review.findings, 1)
    )
    return "\n\n".join(sections) + "\n"

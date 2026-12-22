"""Check the root pyproject.toml for TOML syntax errors."""

import stat
import tomllib
from dataclasses import dataclass
from pathlib import Path

from exp_codex_app_server.review_contract import (
    Finding,
    ReviewResult,
    ReviewerSummary,
    SourceLocation,
)
from collections.abc import Awaitable, Callable

type ActivityCallback = Callable[[str], Awaitable[None]]


@dataclass(frozen=True)
class PyprojectReviewRequest:
    """Small request shape owned by this standalone reviewer experiment."""

    repo_path: Path
    lenses: tuple[str, ...]
    scope: str = "repository"
    guidance: str = ""

LENSES = {"toml-syntax": "TOML syntax"}
DEFAULT_LENSES = list(LENSES)


async def review_pyproject(
    request: PyprojectReviewRequest, on_activity: ActivityCallback
) -> ReviewResult:
    """Report the first parser error. An unreadable file fails the review."""
    if request.lenses != ("toml-syntax",):
        raise ValueError("The pyproject reviewer supports only the toml-syntax lens")
    if request.scope != "repository":
        raise ValueError("The pyproject reviewer requires repository scope")
    if request.guidance.strip():
        raise ValueError("The pyproject reviewer does not accept free-text guidance")

    await on_activity("Checking pyproject.toml syntax")
    path = request.repo_path / "pyproject.toml"
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f"Expected a regular file at {path}")

    lens = LENSES["toml-syntax"]
    findings = []
    try:
        with path.open("rb") as source:
            tomllib.load(source)
    except UnicodeDecodeError as error:
        raise ValueError(f"Expected UTF-8 in {path}") from error
    except tomllib.TOMLDecodeError as error:
        location = SourceLocation(
            path=path.name, side="head", start_line=error.lineno, end_line=error.lineno
        )
        findings.append(
            Finding(
                title="Invalid TOML syntax",
                severity="high",
                description="A TOML parser cannot load the project configuration.",
                recommendation="Correct the syntax at the reported location and check again.",
                reviewers=[lens],
                locations=[location],
                evidence=str(error),
                impact=None,
                confidence="established",
            )
        )

    summary = "Found a syntax error." if findings else "Valid TOML."
    return ReviewResult(
        summary="Checked the root pyproject.toml for TOML syntax errors.",
        reviewer_summaries=[ReviewerSummary(reviewer=lens, summary=summary)],
        findings=findings,
    )

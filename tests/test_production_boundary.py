"""Smoke tests for the installed production package API."""

from exp_codex_app_server.markdown_report import render_markdown
from exp_codex_app_server.review_contract import ReviewResult


def test_review_result_renders_without_experimental_modules() -> None:
    result = ReviewResult.model_validate(
        {
            "summary": "Review completed.",
            "reviewer_summaries": [],
            "findings": [],
        }
    )

    report = render_markdown(result)

    assert report.startswith("# Review report\n")
    assert "Review completed." in report
    assert "No findings." in report

"""Offline reports rendered from the same saved review session."""

from html.parser import HTMLParser
from pathlib import Path

import pytest

from exp_codex_app_server.html_report import render_html, render_html_fragments
from exp_codex_app_server.markdown_report import render_markdown
from exp_codex_app_server.review_artifact import dumps_session, loads_session
from exp_codex_app_server.review_contract import (
    Finding,
    ResolvedScope,
    ResolvedSource,
    ReviewerRequest,
    ReviewRequest,
    ReviewResult,
    RunnerOption,
    ScopeRequest,
    SourceContext,
    SourceLocation,
    StrategyRequest,
)
from exp_codex_app_server.review_session import (
    ReviewerApplicability,
    ReviewerCoverage,
    ReviewRunOutcome,
    ReviewSession,
)


def make_session(target: Path) -> ReviewSession:
    request = ReviewRequest(
        target=str(target),
        scope=ScopeRequest(kind="repository", paths=("src",)),
        reviewers=(
            ReviewerRequest(reviewer="grug", runner="codex"),
            ReviewerRequest(reviewer="toml", runner="lint"),
            ReviewerRequest(reviewer="skeptic", runner="codex"),
        ),
        strategies=(StrategyRequest(runner="codex", strategy="independent"),),
        options=(RunnerOption(runner="codex", name="model", value="review=model=x"),),
    )
    excerpt = 'payload = "<script>alert(1)</script>"\n# ```'
    findings = [
        Finding(
            title="High issue <script>",
            severity="high",
            description="Description with <b>markup</b>.",
            recommendation="Fix it & keep the text literal.",
            reviewers=["grug"],
            locations=[SourceLocation(
                path="src/a.py",
                side="head",
                start_line=1,
                end_line=1,
                context=SourceContext(
                    status="captured",
                    first_line=1,
                    last_line=2,
                    excerpt=excerpt,
                    source_kind="working_tree",
                    identity_known=False,
                    digest="sha256:digest",
                ),
            )],
            evidence="Evidence",
            impact=None,
            confidence="established",
        ),
        Finding(
            title="Low issue",
            severity="low",
            description="Another finding.",
            recommendation="Consider this.",
            reviewers=["grug"],
            locations=[SourceLocation(
                path="README.unknown",
                side="head",
                start_line=1,
                end_line=1,
                context=SourceContext(
                    status="captured",
                    first_line=1,
                    last_line=1,
                    excerpt="<img src=x onerror=alert(1)>",
                    source_kind="working_tree",
                    identity_known=False,
                ),
            )],
            evidence=None,
            impact=None,
            confidence="suspected",
        ),
    ]
    success = ReviewResult(
        summary="Original run summary.",
        reviewer_summaries=[],
        findings=findings,
    )
    return ReviewSession(
        request=request,
        resolved_scope=ResolvedScope(
            request=request.scope,
            head=ResolvedSource(side="head", kind="working_tree"),
        ),
        applicability=(
            ReviewerApplicability(reviewer="grug", status="applicable"),
            ReviewerApplicability(reviewer="toml", status="not_applicable", reason="No TOML input."),
            ReviewerApplicability(reviewer="skeptic", status="applicable"),
        ),
        coverage=(
            ReviewerCoverage(reviewer="grug", runner="codex", status="succeeded"),
            ReviewerCoverage(reviewer="toml", runner="lint", status="not_applicable", reason="No TOML input."),
            ReviewerCoverage(reviewer="skeptic", runner="codex", status="failed", reason="Runner timed out."),
        ),
        runs=(
            ReviewRunOutcome(
                runner="codex",
                strategy="independent",
                reviewers=("grug",),
                status="completed",
                result=success,
            ),
            ReviewRunOutcome(
                runner="codex",
                strategy="independent",
                reviewers=("skeptic",),
                status="failed",
                error="Runner timed out.",
            ),
        ),
        status="partial",
    )


def test_file_and_saved_artifact_reports_are_identical_without_checkout(tmp_path: Path) -> None:
    target = tmp_path / "checkout"
    target.mkdir()
    session = make_session(target)
    markdown = render_markdown(session)
    html = render_html(session)
    saved = loads_session(dumps_session(session))
    target.rmdir()

    assert render_markdown(saved) == markdown
    assert render_html(saved) == html
    assert "Captured source context" in markdown
    assert "Captured source context" in html
    assert "Options" in markdown and "model=review=model=x" in markdown
    assert "Options" in html and "model=review=model=x" in html
    assert "Paths" in markdown and "src" in html
    assert html.count("<script>") == 1 and "&lt;script&gt;" in html


def test_markdown_fence_exceeds_backtick_run_in_excerpt(tmp_path: Path) -> None:
    markdown = render_markdown(make_session(tmp_path))

    assert "````python\npayload = \"<script>alert(1)</script>\"\n# ```\n````" in markdown
    assert "```\n<img src=x onerror=alert(1)>\n```" in markdown


def test_html_is_standalone_escaped_navigable_and_highlights_known_code(tmp_path: Path) -> None:
    html = render_html(make_session(tmp_path))
    interactive_html = render_html(make_session(tmp_path), interactive=True)

    assert html.startswith("<!doctype html>")
    assert "<style>" in html and '<pre class="source highlight">' in html
    highlighted = html.split('<pre class="source highlight">', 1)[1].split("</pre>", 1)[0]
    assert '<span class="line-numbers" aria-hidden="true"><span class="line-number cited">1</span><span class="line-number">2</span></span>' in highlighted
    assert "\n" in highlighted
    assert "user-select:none" in html
    assert "href=\"#coverage\"" in html
    assert "href=\"#run-1\"" in html and "href=\"#finding-1\"" in html
    assert "href=\"#overview\"" in html
    assert html.count("<script>") == 1 and "&lt;script&gt;" in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html
    assert "http://" not in html and "https://" not in html
    assert 'data-show="$severity' in interactive_html


def test_standalone_system_theme_css_is_scoped_from_shared_fragments(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    html = render_html(session)
    navigation, _document = render_html_fragments(session, interactive=True)

    assert '<body id="overview" class="standalone-report" data-theme="system">' in html
    assert "body.standalone-report {" in html
    assert ".layout {width:100%;max-width:96rem" in html
    assert "grid-template-columns:minmax(12rem,16rem) minmax(0,1fr)" in html
    assert "@media(max-width:760px)" in html
    assert "color-scheme: light" in html
    assert "--page-background:Canvas" in html
    assert "@media not (prefers-color-scheme: light) and not (prefers-color-scheme: dark)" in html
    assert 'body.standalone-report[data-theme="system"] .highlight *' in html
    assert "@media screen and (prefers-color-scheme: light)" in html
    assert "@media screen and (prefers-color-scheme: dark)" in html
    assert "@media print" in html
    assert "body.standalone-report pre," in html
    assert "body.standalone-report p code" in html
    assert 'body.standalone-report[data-theme="system"] .highlight' in html
    assert 'body.standalone-report[data-theme="dark"] .highlight' in html
    assert 'body.standalone-report[data-theme="dark"] .high' in html
    assert 'body.standalone-report[data-theme="dark"] .medium' in html
    assert 'body.standalone-report[data-theme="dark"] .low' in html
    assert "@media screen and (prefers-color-scheme: dark)" not in navigation
    assert "body.standalone-report" not in navigation


def test_standalone_theme_control_is_native_and_updates_only_open_document(tmp_path: Path) -> None:
    html = render_html(make_session(tmp_path))

    assert '<fieldset class="theme-control"><legend>Color theme</legend>' in html
    assert 'name="report-theme" value="system" checked>System' in html
    assert 'name="report-theme" value="light">Light' in html
    assert 'name="report-theme" value="dark">Dark' in html
    assert 'document.body.dataset.theme = control.value' in html
    assert "localStorage" not in html


def test_html_keeps_source_and_inline_code_readable_and_escaped(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    run = session.runs[0]
    finding = run.result.findings[0]
    location = finding.locations[0]
    source = '\n    if value < limit:\n        return "<tag>"\n\n'
    location = location.model_copy(update={
        "context": location.context.model_copy(update={"excerpt": source}),
    })
    finding = finding.model_copy(update={
        "description": "Use `value < limit` and <script>.",
        "locations": [location],
    })
    run = run.model_copy(update={
        "result": run.result.model_copy(update={"findings": [finding]}),
    })
    html = render_html(session.model_copy(update={"runs": (run,)}))

    class CodeBlockParser(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self.in_source = False
            self.in_code = False
            self.source = ""

        def handle_starttag(self, tag: str, attrs: list) -> None:
            if tag == "pre":
                self.in_source = "source" in dict(attrs).get("class", "").split()
            elif tag == "code" and self.in_source:
                self.in_code = True

        def handle_endtag(self, tag: str) -> None:
            if tag == "code":
                self.in_code = False
            elif tag == "pre":
                self.in_source = False

        def handle_data(self, data: str) -> None:
            if self.in_code:
                self.source += data

    parser = CodeBlockParser()
    parser.feed(html)
    assert parser.source == source
    assert "pre.highlight {background:#f3f5f4;color:#1c3035}" in html
    assert "<code>value &lt; limit</code> and &lt;script&gt;." in html
    assert html.count("<script>") == 1


def test_html_source_line_numbers_start_at_captured_context_bound(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    run = session.runs[0]
    finding = run.result.findings[0]
    location = finding.locations[0].model_copy(update={
        "start_line": 10,
        "end_line": 15,
        "context": finding.locations[0].context.model_copy(update={
            "first_line": 7,
            "last_line": 18,
            "excerpt": "\n".join(f"line {line}" for line in range(7, 19)),
        }),
    })
    finding = finding.model_copy(update={"locations": [location]})
    run = run.model_copy(update={
        "result": run.result.model_copy(update={"findings": [finding]}),
    })
    html = render_html(session.model_copy(update={"runs": (run,)}))

    assert "lines 7–18" in html
    assert '<span class="line-numbers" aria-hidden="true">' in html
    assert '<span class="line-number">7</span><span class="line-number">8</span>' in html
    assert '<span class="line-number">9</span><span class="line-number cited">10</span>' in html
    assert '<span class="line-number cited">15</span><span class="line-number">16</span>' in html
    assert '<span class="line-number">18</span></span><code>' in html
    assert "user-select:none" in html
    assert "pre.source .line-number.cited {color:var(--text-color);font-weight:700}" in html
    assert "--muted-color:#536867" in html
    assert "--muted-color:#adc1bd" in html


def test_exact_filter_keeps_coverage_outcomes_and_original_counts(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    markdown = render_markdown(session, severity="high")
    html = render_html(session, severity="high")

    for report in (markdown, html):
        assert "1 of 2." in report
        assert "Original run summary." in report
        assert "No TOML input." in report
        assert "Runner timed out." in report
        assert "High issue" in report
        assert "Low issue" not in report


def test_filter_with_no_matches_is_distinct_from_empty_success(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    markdown = render_markdown(session, severity="info")
    html = render_html(session, severity="info")

    assert "No findings match the filter." in markdown
    assert "No findings match severity info." in html
    assert "No findings: successful empty result." not in markdown
    assert "No findings: successful empty result." not in html


def test_unavailable_context_and_empty_success_remain_explicit(tmp_path: Path) -> None:
    session = make_session(tmp_path)
    success = session.runs[0]
    empty_result = success.result.model_copy(update={"findings": []})
    empty_run = success.model_copy(update={"result": empty_result})
    report_session = session.model_copy(update={"runs": (empty_run, session.runs[1])})
    markdown = render_markdown(report_session)
    html = render_html(report_session)
    assert "No findings: successful empty result." in markdown
    assert "No findings: successful empty result." in html

    location = session.runs[0].result.findings[0].locations[0]
    unavailable_context = location.context.model_copy(update={
        "status": "unavailable", "first_line": None, "last_line": None, "excerpt": None,
    })
    unavailable_location = location.model_copy(update={"context": unavailable_context})
    finding = session.runs[0].result.findings[0].model_copy(update={
        "locations": [unavailable_location],
    })
    result = session.runs[0].result.model_copy(update={"findings": [finding]})
    unavailable_run = session.runs[0].model_copy(update={"result": result})
    unavailable_session = session.model_copy(update={"runs": (unavailable_run, session.runs[1])})
    markdown = render_markdown(unavailable_session)
    html = render_html(unavailable_session)
    assert "Unavailable source context" in markdown
    assert "Unavailable source context" in html
    assert "payload =" not in markdown and "payload =" not in html


def test_invalid_severity_is_rejected_even_without_runner_outcomes(tmp_path: Path) -> None:
    session = make_session(tmp_path).model_copy(update={"runs": ()})

    with pytest.raises(ValueError, match="Unknown severity"):
        render_markdown(session, severity="urgent")
    with pytest.raises(ValueError, match="Unknown severity"):
        render_html(session, severity="urgent")

"""Standalone reports with native fragment navigation and no external assets."""

from html import escape

from .report_view import report_sections, report_title
from .review_contract import Finding, ReviewResult, Severity, SourceLocation
from .review_session import SessionResult
from .review_source import Resolver, location_label, unverified


_STYLE = """
* {box-sizing:border-box}
body {margin:0;background:#f8f9f6;color:#1c3035;font:16px/1.55 system-ui,sans-serif;
      overflow-wrap:anywhere;border-top:5px solid #12675e}
.layout {max-width:1120px;margin:auto;padding:4vw;display:grid;
         grid-template-columns:minmax(14rem,1fr) minmax(0,2.7fr);gap:4vw}
nav {align-self:start;position:sticky;top:2rem;max-height:90vh;overflow:auto}
a {color:#12675e;text-underline-offset:.22em}
a:focus-visible {outline:3px solid #008b7a}
nav a {display:block;padding:.7rem 0;border-bottom:1px solid #ced9d6;
       text-decoration:none;font-weight:600}
nav a:hover {text-decoration:underline}
nav span {font:14px monospace;margin-right:.6rem;color:#586865}
h1,h2 {font-family:Georgia,serif;line-height:1.15;letter-spacing:-.025em;margin:0}
h1 {font-size:clamp(2.5rem,5vw,4rem)}
h2 {font-size:1.8rem;margin:.7rem 0}
h3,nav strong {font-size:.79rem;letter-spacing:.09em;text-transform:uppercase;color:#536867}
h3 {margin:1.4rem 0 .25rem}
p {margin:.25rem 0;white-space:pre-wrap}
header {margin-bottom:1.5rem}
header+p {font-size:1.18rem;margin-bottom:1.5rem}
h2[id] {margin-top:2rem;scroll-margin-top:1rem}
article {background:white;border:1px solid #d5ded9;border-radius:12px;
         padding:clamp(1rem,3vw,2rem);margin:2rem 0;scroll-margin-top:1rem}
article:target {outline:2px solid #12675e}
small {color:#536867;font-size:.88rem}
b {background:#e8eef0;padding:.2rem .55rem;border-radius:5px;margin-right:.6rem}
.high {background:#fce3e0;color:#982d1d}
.medium {background:#fef0cf;color:#744607}
.low {background:#dff4ea;color:#135847}
.location {border-top:1px solid #d5ded9;padding:.7rem 0}
.location small {display:block}
pre {overflow:auto;background:#1c3035;color:#f8f9f6;padding:1rem;border-radius:6px}
article a {display:inline-block;margin-top:1rem;font-size:.9rem}
@media(max-width:760px) {
  .layout {display:flex;flex-direction:column;padding:1.2rem;gap:1.5rem}
  nav {position:static;max-height:none;width:100%}
  main {min-width:0}
}
@media print {
  .layout {display:block;padding:0} nav,article a {display:none}
  article {break-inside:avoid} pre {white-space:pre-wrap}
}
"""


def _location(location: SourceLocation, resolve: Resolver) -> str:
    result = resolve(location)
    snippet = ""
    if result.excerpt is not None:
        snippet = f"<pre><code>{escape(result.excerpt)}</code></pre>"
    return (
        f'<div class="location"><code>{escape(location_label(location))}</code>'
        f"<small>{escape(result.label)}</small>{snippet}</div>"
    )


def _finding(index: int, finding: Finding, resolve: Resolver, interactive: bool = False) -> str:
    reviewers = escape(", ".join(finding.reviewers)) or "Unattributed"
    severity = escape(finding.severity)
    parts = [
        f'<article id="finding-{index}" tabindex="-1"'
        f'{f" data-show=\"$severity == \'all\' || $severity == \'{severity}\'\" data-class:selected=\"$selectedFinding == \'finding-{index}\'\"" if interactive else ""}>',
        f'<small><b class="{severity}">{severity.capitalize()}</b>Finding {index}</small>',
        f"<h2>{escape(finding.title)}</h2>",
        f"<small>{reviewers}</small>",
        f"<p>{escape(finding.description)}</p>",
    ]
    for label, value in (
        ("Evidence", finding.evidence),
        ("Confidence", finding.confidence),
        ("Impact", finding.impact),
        ("Recommendation", finding.recommendation),
    ):
        if value is not None:
            parts.append(f"<h3>{label}</h3><p>{escape(value)}</p>")
    if finding.locations:
        parts.append("<h3>Locations</h3>")
        parts.extend(_location(location, resolve) for location in finding.locations)
    parts.append('<a href="#overview">Back to overview ↑</a></article>')
    return "\n".join(parts)


def _render_html_parts(
    review: ReviewResult | SessionResult,
    resolve: Resolver = unverified,
    *,
    severity: Severity | None = None,
    interactive: bool = False,
    run_resolvers: dict[int, Resolver] | None = None,
) -> tuple[str, str, str]:
    """Build title, navigation and main content from supplied evidence."""
    title = report_title(review)
    nav = []
    content = []
    index = 0
    section_resolvers = run_resolvers or {}
    for number, section in enumerate(report_sections(review, severity, resolve), 1):
        if section.heading:
            label = escape(section.heading)
            nav.append(f'<a href="#run-{number}">{label}</a>')
            content.append(f'<h2 id="run-{number}">{label}</h2>')
        if section.note:
            content.append(f"<p><strong>{escape(section.note)}</strong></p>")
        if section.review is None:
            continue
        if severity is not None:
            content.append("<h3>Original summaries (unfiltered)</h3>")
        content.append(f"<p>{escape(section.review.summary)}</p>")
        content.extend(
            f"<p><strong>{escape(item.reviewer)}</strong> · {escape(item.summary)}</p>"
            for item in section.review.reviewer_summaries
        )
        for finding in section.findings:
            index += 1
            visibility = (
                f' data-show="$severity == \'all\' || $severity == \'{escape(finding.severity)}\'"'
                if interactive else ""
            )
            selected = (
                f' data-class:selected="$selectedFinding == \'finding-{index}\'"'
                f' data-on:click="$selectedFinding = \'finding-{index}\'"'
                if interactive else ""
            )
            nav.append(
                f'<a href="#finding-{index}"{visibility}{selected}>'
                f'<span>{index:02}</span>{escape(finding.title)}</a>'
            )
            finding_resolver = section_resolvers.get(number, resolve) if isinstance(review, SessionResult) else resolve
            content.append(_finding(index, finding, finding_resolver, interactive))
    if interactive:
        counts = {
            severity_name: sum(
                finding.severity == severity_name
                for run in review.runs
                for finding in (run.result.findings if run.status == "completed" else ())
            ) if isinstance(review, SessionResult) else sum(
                finding.severity == severity_name for finding in review.findings
            )
            for severity_name in ("high", "medium", "low", "info")
        }
        total = sum(counts.values())
        filter_controls = '<div class="filter-controls" aria-label="Filter findings by severity">' + "".join(
            f'<button type="button" data-on:click="$severity = \'{key}\'; $selectedFinding = \'\'" '
            f'data-class:filter-active="$severity == \'{key}\'" '
            f'data-attr:aria-pressed="$severity == \'{key}\'"><span>{label}</span> ({count})</button>'
            for key, label, count in (
                ("all", "All", total), ("high", "High", counts["high"]),
                ("medium", "Medium", counts["medium"]),
                ("low", "Low", counts["low"]), ("info", "Info", counts["info"]),
            )
        ) + "</div>"
        empty_filter = '<p data-show="$visibleCount == 0">No findings at this severity.</p>'
        nav_prefix = f'<p>Showing <span data-text="$visibleCount">{total}</span> findings</p>{filter_controls}{empty_filter}'
    else:
        nav_prefix = ""
    navigation = f'<nav id="findings-navigation" aria-label="Findings">{nav_prefix}<strong>Findings shown · {index}</strong>{"".join(nav)}</nav>'
    main = f'<main id="review-document"><header><h1>{title}</h1></header>{"".join(content)}</main>'
    return title, navigation, main


def render_html(
    review: ReviewResult | SessionResult,
    resolve: Resolver = unverified,
    *,
    severity: Severity | None = None,
    interactive: bool = False,
    run_resolvers: dict[int, Resolver] | None = None,
) -> str:
    """Render a standalone report from the same fragments used by the web app."""
    title, navigation, main = _render_html_parts(
        review, resolve, severity=severity, interactive=interactive, run_resolvers=run_resolvers
    )
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><style>{_STYLE}</style></head>
<body id="overview"><div class="layout">{navigation}{main}</div></body></html>'''


def render_html_fragments(
    review: ReviewResult | SessionResult,
    resolve: Resolver = unverified,
    *,
    severity: Severity | None = None,
    interactive: bool = False,
    run_resolvers: dict[int, Resolver] | None = None,
) -> tuple[str, str]:
    """Return the same navigation and report body used by the standalone page."""
    _title, navigation, main = _render_html_parts(
        review, resolve, severity=severity, interactive=interactive, run_resolvers=run_resolvers
    )
    # Datastar patches only body fragments, so carry the shared report CSS
    # along with the first navigation patch. Saved pages use the same styles
    # from their document head.
    navigation = navigation.replace(
        'aria-label="Findings">',
        f'aria-label="Findings"><style>{_STYLE}</style>',
        1,
    )
    main = main.replace('<main id="review-document">', '<div id="review-document">', 1)
    main = main.replace("</main>", "</div>", 1)
    return navigation, main

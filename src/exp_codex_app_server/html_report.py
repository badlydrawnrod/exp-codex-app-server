"""Standalone reports with native fragment navigation and no external assets."""

import re
from html import escape

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_for_filename
from pygments.util import ClassNotFound

from .report_view import (
    report_sections,
    report_title,
    validate_severity,
)
from .report_view import session_details as get_session_details
from .review_contract import Finding, ReviewResult, Severity, SourceLocation
from .review_session import ReviewSession, SessionResult
from .review_source import Resolver, location_label, unverified

_STYLE = """
* {box-sizing:border-box}
body {margin:0;background:#f8f9f6;color:#1c3035;font:16px/1.55 system-ui,sans-serif;
      overflow-wrap:anywhere;border-top:5px solid #12675e}
.layout {width:100%;max-width:96rem;margin:auto;padding:clamp(1rem,3vw,3rem);display:grid;
         grid-template-columns:minmax(12rem,16rem) minmax(0,1fr);gap:clamp(1.5rem,3vw,3rem)}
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
pre {overflow:auto;background:#f3f5f4;color:#1c3035;padding:1rem;border-radius:6px;
     white-space:pre;overflow-wrap:normal;tab-size:4;font: .9rem/1.55 ui-monospace,monospace}
pre.highlight {background:#f3f5f4;color:#1c3035}
pre code {font:inherit}
pre.source {display:grid;grid-template-columns:max-content minmax(0,1fr);gap:1rem}
pre.source .line-numbers {color:var(--muted-color,#71817e);text-align:right;
                          border-right:1px solid var(--border-color,#ced9d6);
                          padding-right:.8rem;user-select:none}
pre.source .line-number {display:block}
pre.source .line-number.cited {color:var(--text-color);font-weight:700}
pre.source code {white-space:pre}
p code {font:.9em ui-monospace,monospace;background:#edf1ef;color:#21433f;
        padding:.08em .25em;border-radius:3px;white-space:break-spaces}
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

_PYGMENTS_STYLE = HtmlFormatter().get_style_defs(".highlight")
_DARK_PYGMENTS_STYLE = HtmlFormatter(style="monokai").get_style_defs(
    'body.standalone-report[data-theme="dark"] .highlight'
)


def _source_snippet(
    excerpt: str, first_line: int, source: str, *,
    cited_start: int | None = None, cited_end: int | None = None,
    highlighted: bool = False,
) -> str:
    """Render source with a non-selectable gutter outside the code text."""
    line_count = max(1, len(excerpt.splitlines()))
    line_numbers = []
    for offset in range(line_count):
        line_number = first_line + offset
        cited = cited_start is not None and cited_end is not None and cited_start <= line_number <= cited_end
        class_name = "line-number cited" if cited else "line-number"
        line_numbers.append(f'<span class="{class_name}">{line_number}</span>')
    class_name = "source highlight" if highlighted else "source"
    return (
        f'<pre class="{class_name}"><span class="line-numbers" aria-hidden="true">'
        f"{''.join(line_numbers)}</span><code>{source}</code></pre>"
    )

_STANDALONE_THEME_STYLE = """
body.standalone-report {
  color-scheme: normal;
  --page-background:Canvas;
  --text-color:CanvasText;
  --surface-background:Canvas;
  --border-color:GrayText;
  --muted-color:GrayText;
  --link-color:LinkText;
  --focus-color:Highlight;
  --code-background:Canvas;
  --code-color:CanvasText;
  --source-background:Canvas;
  --badge-background:ButtonFace;
  background:var(--page-background);
  color:var(--text-color);
}
body.standalone-report a {color:var(--link-color)}
body.standalone-report a:focus-visible {outline-color:var(--focus-color)}
body.standalone-report article {
  background:var(--surface-background);border-color:var(--border-color)
}
body.standalone-report article:target {outline-color:var(--link-color)}
body.standalone-report h3,
body.standalone-report nav strong,
body.standalone-report small {color:var(--muted-color)}
body.standalone-report nav span {color:var(--muted-color)}
body.standalone-report nav a {border-color:var(--border-color)}
body.standalone-report b {background:var(--badge-background,#e8eef0)}
body.standalone-report .location {border-color:var(--border-color)}
body.standalone-report pre,
body.standalone-report pre.highlight {
  background:var(--source-background);color:var(--text-color)
}
body.standalone-report p code {
  background:var(--code-background);color:var(--code-color)
}
body.standalone-report .theme-control {
  border:1px solid var(--border-color);border-radius:8px;padding:.6rem .8rem;
  margin:0 0 1.2rem
}
body.standalone-report .theme-control legend {
  color:var(--muted-color);font-size:.79rem;font-weight:600
}
body.standalone-report .theme-control label {
  display:inline-flex;align-items:center;gap:.35rem;margin-right:.7rem
}
body.standalone-report .theme-control input {accent-color:var(--link-color)}
"""

_LIGHT_STANDALONE_THEME_STYLE = """
body.standalone-report[data-theme="light"] {
  color-scheme:light;
  --page-background:#f8f9f6;
  --text-color:#1c3035;
  --surface-background:white;
  --border-color:#d5ded9;
  --muted-color:#536867;
  --link-color:#12675e;
  --focus-color:#008b7a;
  --code-background:#edf1ef;
  --code-color:#21433f;
  --source-background:#f3f5f4;
  --badge-background:#e8eef0;
}
"""

_DARK_STANDALONE_THEME_STYLE = """
body.standalone-report[data-theme="dark"] {
  color-scheme:dark;
  --page-background:#111b1c;
  --text-color:#e3eeec;
  --surface-background:#192728;
  --border-color:#3a504f;
  --muted-color:#adc1bd;
  --link-color:#7dd9cb;
  --focus-color:#9cf3e5;
  --code-background:#253837;
  --code-color:#d3eee8;
  --source-background:#172322;
  --badge-background:#2b4140;
}
body.standalone-report[data-theme="dark"] .high {background:#512b28;color:#ffb4a9}
body.standalone-report[data-theme="dark"] .medium {background:#4a391b;color:#ffdc91}
body.standalone-report[data-theme="dark"] .low {background:#1f4035;color:#a8e5c5}
"""


def _prose(value: str) -> str:
    """Escape prose while rendering single-backtick code spans."""
    return "".join(
        f"<code>{escape(part[1:-1])}</code>" if index % 2 else escape(part)
        for index, part in enumerate(re.split(r"(`[^`\n]+`)", value))
    )


def _theme_control() -> str:
    return '''<fieldset class="theme-control"><legend>Color theme</legend>
<label><input type="radio" name="report-theme" value="system" checked>System</label>
<label><input type="radio" name="report-theme" value="light">Light</label>
<label><input type="radio" name="report-theme" value="dark">Dark</label>
</fieldset>'''


def _standalone_theme_css() -> str:
    system_dark_style = _DARK_STANDALONE_THEME_STYLE.replace(
        '[data-theme="dark"]', '[data-theme="system"]'
    )
    system_dark_pygments = _DARK_PYGMENTS_STYLE.replace(
        '[data-theme="dark"]', '[data-theme="system"]'
    )
    system_light_style = _LIGHT_STANDALONE_THEME_STYLE.replace(
        '[data-theme="light"]', '[data-theme="system"]'
    )
    print_light_style = _LIGHT_STANDALONE_THEME_STYLE.replace(
        'body.standalone-report[data-theme="light"]', 'body.standalone-report'
    )
    return "\n".join((
        _STANDALONE_THEME_STYLE,
        "@media screen {\n"
        + _LIGHT_STANDALONE_THEME_STYLE
        + _DARK_STANDALONE_THEME_STYLE
        + _DARK_PYGMENTS_STYLE
        + "\n}",
        "@media screen and (prefers-color-scheme: light) {\n"
        + system_light_style
        + _PYGMENTS_STYLE
        + "\n}",
        "@media not (prefers-color-scheme: light) and not (prefers-color-scheme: dark) {\n"
        'body.standalone-report[data-theme="system"] .highlight * {color:inherit!important;background:transparent!important}\n}',
        "@media screen and (prefers-color-scheme: dark) {\n"
        + system_dark_style + system_dark_pygments + "\n}",
        "@media print {\n" + print_light_style + "\n}",
    ))


def _location(location: SourceLocation, resolve: Resolver) -> str:
    if location.context is not None:
        context = location.context
        if context.status == "captured":
            label = f"Captured source context · lines {context.first_line}–{context.last_line}"
            if context.revision:
                label += f" · revision {context.revision}"
            elif not context.identity_known:
                label += " · source identity unknown"
            try:
                lexer = get_lexer_for_filename(location.path, stripnl=False, ensurenl=False)
            except ClassNotFound:
                code = _source_snippet(
                    context.excerpt or "", context.first_line or 1,
                    escape(context.excerpt or ""),
                    cited_start=location.start_line, cited_end=location.end_line,
                )
            else:
                excerpt = context.excerpt or ""
                code = _source_snippet(
                    excerpt, context.first_line or 1,
                    highlight(excerpt, lexer, HtmlFormatter(nowrap=True)),
                    cited_start=location.start_line, cited_end=location.end_line,
                    highlighted=True,
                )
        else:
            label = "Unavailable source context"
            if not context.identity_known:
                label += " · source identity unknown"
            elif context.revision:
                label += f" · revision {context.revision}"
            code = ""
        return (
            f'<div class="location"><code>{escape(location_label(location))}</code>'
            f"<small>{escape(label)}</small>{code}</div>"
        )
    result = resolve(location)
    snippet = ""
    if result.excerpt is not None:
        snippet = _source_snippet(
            result.excerpt, location.start_line or 1, escape(result.excerpt),
            cited_start=location.start_line, cited_end=location.end_line,
        )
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
        f"<p>{_prose(finding.description)}</p>",
    ]
    for label, value in (
        ("Evidence", finding.evidence),
        ("Confidence", finding.confidence),
        ("Impact", finding.impact),
        ("Recommendation", finding.recommendation),
    ):
        if value is not None:
            parts.append(f"<h3>{label}</h3><p>{_prose(value)}</p>")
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
    if isinstance(review, ReviewSession):
        nav.append('<a href="#coverage">Reviewer coverage</a>')
        content.append('<section id="coverage"><h2>Reviewer coverage</h2><ul>')
        applicability = {item.reviewer: item for item in review.applicability}
        for item in review.coverage:
            app = applicability[item.reviewer]
            detail = f"{item.reviewer} · {item.runner} · {item.status}"
            if app.status == "not_applicable":
                detail += " · not applicable"
            reason = item.reason or app.reason
            if reason:
                detail += f" · {reason}"
            content.append(f"<li>{escape(detail)}</li>")
        if not review.coverage:
            content.append("<li>No reviewers were requested.</li>")
        content.append("</ul></section>")
        if not review.runs and any(item.status == "not_applicable" for item in review.coverage):
            content.append(
                '<p>No runner execution was needed because the requested reviewers had no applicable input.</p>'
            )
    for number, section in enumerate(report_sections(review, severity, resolve), 1):
        if section.heading:
            label = escape(section.heading)
            nav.append(f'<a href="#run-{number}">{label}</a>')
            content.append(f'<h2 id="run-{number}">{label}</h2>')
        if section.note:
            content.append(f"<p><strong>{escape(section.note)}</strong></p>")
        if section.review is None:
            content.append('<a href="#overview">Back to overview ↑</a>')
            continue
        if isinstance(review, (SessionResult, ReviewSession)):
            original = len(section.review.findings)
            shown = len(section.findings)
            content.append(f"<p><strong>Findings shown:</strong> {shown} of {original}.</p>")
            if severity is not None and original and not shown:
                content.append(f"<p>No findings match severity {escape(severity)}.</p>")
            elif original == 0 and isinstance(review, ReviewSession):
                content.append("<p>No findings: successful empty result.</p>")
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
        if section.heading:
            content.append('<a href="#overview">Back to overview ↑</a>')
    if interactive:
        counts = {
            severity_name: sum(
                finding.severity == severity_name
                for run in review.runs
                for finding in (run.result.findings if run.status == "completed" else ())
            ) if isinstance(review, (SessionResult, ReviewSession)) else sum(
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
    session_details = (
        "".join(
            f'<p><strong>{escape(label)}:</strong> {escape(value)}</p>'
            for label, value in get_session_details(review)
        )
        if isinstance(review, ReviewSession)
        else ""
    )
    main = f'<main id="review-document"><header><h1>{title}</h1>{session_details}</header>{"".join(content)}</main>'
    return title, navigation, main


def render_html(
    review: ReviewResult | SessionResult | ReviewSession,
    resolve: Resolver = unverified,
    *,
    severity: Severity | None = None,
    interactive: bool = False,
    run_resolvers: dict[int, Resolver] | None = None,
) -> str:
    """Render a standalone report from the same fragments used by the web app."""
    validate_severity(severity)
    title, navigation, main = _render_html_parts(
        review, resolve, severity=severity, interactive=interactive, run_resolvers=run_resolvers
    )
    navigation = navigation.replace(
        '<nav id="findings-navigation" aria-label="Findings">',
        '<nav id="findings-navigation" aria-label="Findings">' + _theme_control(),
        1,
    )
    css = _STYLE + "\n" + _PYGMENTS_STYLE + "\n" + _standalone_theme_css()
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><style>{css}</style></head>
<body id="overview" class="standalone-report" data-theme="system"><div class="layout">{navigation}{main}</div>
<script>
document.querySelectorAll('input[name="report-theme"]').forEach((control) => {{
  control.addEventListener("change", () => {{
    if (control.checked) document.body.dataset.theme = control.value;
  }});
}});
</script></body></html>'''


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
        f'aria-label="Findings"><style>{_STYLE}{_PYGMENTS_STYLE}</style>',
        1,
    )
    main = main.replace('<main id="review-document">', '<div id="review-document">', 1)
    main = main.replace("</main>", "</div>", 1)
    return navigation, main

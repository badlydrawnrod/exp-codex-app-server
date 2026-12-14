import argparse
import asyncio
import json
from html import escape
from pathlib import Path

from openai_codex import AsyncCodex, Sandbox, TextInput
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, guess_lexer_for_filename
from pygments.util import ClassNotFound
from exp_codex_app_server.review_contract import (
    ReviewResult,
    SourceLocation,
    review_schema,
)
from skill_discovery import discover_bundled_skills


SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2, "info": 3}


def render_excerpt(repo_path: Path, location: SourceLocation) -> str:
    relative_path = Path(location.path)
    if relative_path.is_absolute() or ".." in relative_path.parts:
        return '<p class="excerpt-error">Unsafe or non-repository path; excerpt omitted.</p>'

    source_path = (repo_path / relative_path).resolve()
    if not source_path.is_relative_to(repo_path) or not source_path.is_file():
        return (
            '<p class="excerpt-error">File not found inside the target repository.</p>'
        )

    if location.start_line is None:
        return '<p class="excerpt-error">No line number was provided for this location.</p>'

    try:
        source_lines = source_path.read_text(
            encoding="utf-8", errors="replace"
        ).splitlines()
    except OSError as error:
        return f'<p class="excerpt-error">Could not read file: {escape(str(error))}</p>'

    if not source_lines:
        return '<p class="excerpt-error">File is empty.</p>'

    affected_start = max(1, location.start_line)
    affected_end = max(affected_start, location.end_line or affected_start)
    excerpt_start = max(1, affected_start - 3)
    excerpt_end = min(len(source_lines), affected_end + 3)

    excerpt_lines = source_lines[excerpt_start - 1 : excerpt_end]
    excerpt_text = "\n".join(excerpt_lines)
    try:
        lexer = guess_lexer_for_filename(
            location.path, excerpt_text, stripnl=False, ensurenl=False
        )
    except ClassNotFound:
        lexer = TextLexer(stripnl=False, ensurenl=False)
    formatter = HtmlFormatter(nowrap=True, style="monokai")
    highlighted_lines = highlight(excerpt_text, lexer, formatter).split("\n")
    # Lexers normally preserve line breaks with the options above. Keep report
    # rendering resilient if a lexer still changes the number of output lines.
    highlighted_lines = highlighted_lines[: len(excerpt_lines)]
    if len(highlighted_lines) < len(excerpt_lines):
        highlighted_lines.extend(
            escape(line) for line in excerpt_lines[len(highlighted_lines) :]
        )

    rendered_lines = []
    for line_number in range(excerpt_start, excerpt_end + 1):
        css_class = (
            "source-line affected"
            if affected_start <= line_number <= affected_end
            else "source-line"
        )
        highlighted_text = highlighted_lines[line_number - excerpt_start]
        rendered_lines.append(
            f'<span class="{css_class}">'
            f'<span class="line-number">{line_number}</span>{highlighted_text}</span>'
        )

    return '<pre><code class="highlight">' + "".join(rendered_lines) + "</code></pre>"


def render_report(
    review: ReviewResult,
    repo_path: Path,
    theme: str,
    interactive: bool = False,
) -> str:
    findings = sorted(
        review.findings, key=lambda finding: SEVERITY_RANK[finding.severity]
    )
    light_pygments = HtmlFormatter(style="default").get_style_defs(
        f"body.theme-{theme} .highlight"
    )
    dark_pygments = HtmlFormatter(style="monokai").get_style_defs(
        f"body.theme-{theme} .highlight"
    )
    if theme == "system":
        pygments_css = (
            "@media (prefers-color-scheme: light) {\n"
            + HtmlFormatter(style="default").get_style_defs(
                "body.theme-system .highlight"
            )
            + "}\n@media (prefers-color-scheme: dark) {\n"
            + HtmlFormatter(style="monokai").get_style_defs(
                "body.theme-system .highlight"
            )
            + "}\n"
        )
    elif theme == "light":
        pygments_css = light_pygments
    else:
        pygments_css = dark_pygments
    nav_items = []
    finding_sections = []

    for index, finding in enumerate(findings, start=1):
        finding_id = f"finding-{index}"
        severity = escape(finding.severity)
        title = escape(finding.title)
        reviewers = (
            ", ".join(escape(name) for name in finding.reviewers) or "Unspecified"
        )
        locations_html = []
        for location in finding.locations:
            line_text = str(location.start_line or "?")
            if location.end_line and location.end_line != location.start_line:
                line_text += f"–{location.end_line}"
            location_label = f"{location.path} ({location.side}:{line_text})"
            locations_html.append(
                '<section class="location">'
                f"<h4>{escape(location_label)}</h4>"
                '<p class="excerpt-note">Current working-tree excerpt; affected lines are highlighted.</p>'
                f"{render_excerpt(repo_path, location)}"
                "</section>"
            )

        nav_visibility = (
            f' data-show="$severity == \'all\' || $severity == \'{severity}\'"'
            if interactive
            else ""
        )
        nav_selection = (
            f' data-class:selected="$selectedFinding == \'{finding_id}\'"'
            if interactive
            else ""
        )
        nav_click = (
            f' data-on:click="$selectedFinding = \'{finding_id}\'"'
            if interactive
            else ""
        )
        nav_items.append(
            f"<li{nav_visibility}><a href=\"#{finding_id}\"{nav_selection}{nav_click}>"
            f'<span class="badge {severity}">{severity}</span> {title}</a></li>'
        )
        finding_visibility = (
            f' data-show="$severity == \'all\' || $severity == \'{severity}\'"'
            if interactive
            else ""
        )
        finding_selection = (
            f' data-class:selected="$selectedFinding == \'{finding_id}\'"'
            if interactive
            else ""
        )
        evidence_html = (
            f"<p><strong>Evidence:</strong> {escape(finding.evidence)}</p>"
            if finding.evidence
            else ""
        )
        impact_html = (
            f"<p><strong>Impact:</strong> {escape(finding.impact)}</p>"
            if finding.impact
            else ""
        )
        confidence_html = (
            f'<p class="reviewers"><strong>Confidence:</strong> '
            f"{escape(finding.confidence)}</p>"
            if finding.confidence
            else ""
        )
        finding_sections.append(
            f'<article class="finding" id="{finding_id}"'
            f"{finding_visibility}{finding_selection}>"
            f'<p class="eyebrow"><span class="badge {severity}">{severity}</span> '
            f"Finding {index}</p>"
            f"<h3>{title}</h3>"
            f'<p class="reviewers"><strong>Reviewers:</strong> {reviewers}</p>'
            f"<p>{escape(finding.description)}</p>"
            f"{evidence_html}{impact_html}{confidence_html}"
            f"<p><strong>Recommendation:</strong> {escape(finding.recommendation)}</p>"
            f"{''.join(locations_html)}"
            '<p class="back-top"><a href="#top">Back to top ↑</a></p>'
            "</article>"
        )

    reviewer_summaries = "".join(
        f"<li><strong>{escape(summary.reviewer)}:</strong> {escape(summary.summary)}</li>"
        for summary in review.reviewer_summaries
    )
    summary_html = escape(review.summary)
    repo_label = escape(str(repo_path))
    findings_html = "".join(finding_sections) or '<p class="empty">No findings.</p>'
    nav_html = "".join(nav_items) or '<li class="empty">No findings</li>'
    if interactive:
        counts = {
            severity: sum(finding.severity == severity for finding in findings)
            for severity in ("high", "medium", "low", "info")
        }
        datastar_script = (
            '<script type="module" '
            'src="/static/datastar-v1.0.4.js">'
            "</script>"
        )
        repo_signal = escape(json.dumps(str(repo_path)))
        interactive_attrs = (
            'data-signals="{severity: \'all\', selectedFinding: \'\', '
            'status: \'idle\', elapsedSeconds: 0, activity: \'Waiting to start\', '
            f'repoPath: {repo_signal}, reviewers: '
            "{grug: true, skeptic: true, aiken: false, nasreddin: false, "
            "sisyphus: false, productionization: false, emergingPatterns: false}, guidance: '', "
            f'reviewScope: \'repository\', findingCounts: {{all: {len(findings)}, '
            f'high: {counts["high"]}, medium: {counts["medium"]}, '
            f'low: {counts["low"]}, info: {counts["info"]}}}}}" '
            'data-computed:visible-count="$severity == \'all\' ? '
            '$findingCounts.all : $severity == \'high\' ? $findingCounts.high : '
            '$severity == \'medium\' ? $findingCounts.medium : '
            '$severity == \'low\' ? $findingCounts.low : $findingCounts.info"'
        )
        filter_controls = "".join(
            f'<button type="button" data-on:click="$severity = \'{severity}\'; '
            f'$selectedFinding = \'\'" '
            f'data-class:filter-active="$severity == \'{severity}\'" '
            f'data-attr:aria-pressed="$severity == \'{severity}\'">'
            f"{label} ({count})</button>"
            for severity, label, count in (
                ("all", "All", len(findings)),
                ("high", "High", counts["high"]),
                ("medium", "Medium", counts["medium"]),
                ("low", "Low", counts["low"]),
                ("info", "Info", counts["info"]),
            )
        )
        filter_controls = (
            '<div class="filter-controls" aria-label="Filter findings by severity">'
            + filter_controls
            + "</div>"
        )
        empty_state = (
            '<p class="empty" data-show="$visibleCount == 0">'
            "No findings at this severity.</p>"
        )
        finding_count = '<span data-text="$visibleCount">' + str(len(findings)) + "</span>"
        progress_panel = (
            '<section class="progress-box" aria-label="Codex review progress">'
            '<h2>Codex review</h2>'
            '<div id="review-status" class="review-status" role="status">'
            'Waiting to start · <span data-text="$elapsedSeconds">0</span>s elapsed '
            '<span class="status-label">(idle)</span>'
            '</div>'
            '<p class="activity"><strong>Agent activity:</strong> '
            '<span data-text="$activity">Waiting to start</span></p>'
            '<fieldset class="review-options" data-show="$status == \'idle\' || $status == \'complete\' || $status == \'failed\' || $status == \'cancelled\'">'
            '<legend>Reviewers</legend>'
            '<label><input type="checkbox" data-bind:reviewers.grug> Grug</label>'
            '<label><input type="checkbox" data-bind:reviewers.skeptic> Skeptic</label>'
            '<label><input type="checkbox" data-bind:reviewers.aiken> Aiken Drum</label>'
            '<label><input type="checkbox" data-bind:reviewers.nasreddin> Nasreddin</label>'
            '<label><input type="checkbox" data-bind:reviewers.sisyphus> Sisyphus</label>'
            '<label><input type="checkbox" data-bind:reviewers.productionization> '
            'Productionization</label>'
            '<label><input type="checkbox" data-bind:reviewers.emerging-patterns> '
            'Emerging Patterns</label>'
            '<label class="scope-label">Scope '
            '<select data-bind:review-scope><option value="repository">Entire repository</option>'
            '<option value="current_changes">Current changes</option></select></label>'
            '<label class="path-label">Repository or directory path'
            f'<input type="text" data-bind:repo-path value="{escape(str(repo_path), quote=True)}" '
            'autocomplete="off" spellcheck="false"></label>'
            '<p class="option-help">Use an absolute path or a path beginning with ~. '
            'The field starts with the directory used to launch this server.</p>'
            '<label class="path-label">Additional review guidance'
            '<textarea data-bind:guidance maxlength="4000" rows="4" '
            'placeholder="For example: compare the examples as a family; look for '
            'shared behavior even where their purposes differ."></textarea></label>'
            '<p class="option-help">Optional context for the reviewers (up to 4,000 characters).</p>'
            '</fieldset>'
            '<div id="review-controls" class="review-controls">'
            '<button type="button" data-on:click="@post(\'/reviews\')">'
            'Start review</button></div>'
            '</section>'
        )
    else:
        datastar_script = ""
        interactive_attrs = ""
        filter_controls = ""
        empty_state = ""
        finding_count = str(len(findings))
        progress_panel = ""

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Repository review</title>
  {datastar_script}
  <style>
    {pygments_css}
    :root {{ color-scheme: light; --ink: #20252b; --muted: #5e6872; --line: #d7dde3; --paper: #fff; --wash: #f4f6f8; --link: #145ca8; --high-ink: #8c1d18; --high-bg: #fde3e1; --medium-ink: #754400; --medium-bg: #ffedc2; --low-ink: #245c35; --low-bg: #dff3e4; --line-number: #667; --affected-bg: #e7f4df; --code-frame: #e6e8eb; --error-ink: #762d25; --error-bg: #fff0ee; }}
    body.theme-dark {{ color-scheme: dark; --ink: #e7edf3; --muted: #a8b3bd; --line: #3d4854; --paper: #202a35; --wash: #141a20; --link: #88bcff; --high-ink: #ffc3bd; --high-bg: #5b2928; --medium-ink: #ffdda0; --medium-bg: #51401f; --low-ink: #b5e2bf; --low-bg: #24422d; --line-number: #9eabb8; --affected-bg: #344728; --code-frame: #272822; --error-ink: #ffc3bd; --error-bg: #4c2825; }}
    @media (prefers-color-scheme: dark) {{ body.theme-system {{ color-scheme: dark; --ink: #e7edf3; --muted: #a8b3bd; --line: #3d4854; --paper: #202a35; --wash: #141a20; --link: #88bcff; --high-ink: #ffc3bd; --high-bg: #5b2928; --medium-ink: #ffdda0; --medium-bg: #51401f; --low-ink: #b5e2bf; --low-bg: #24422d; --line-number: #9eabb8; --affected-bg: #344728; --code-frame: #272822; --error-ink: #ffc3bd; --error-bg: #4c2825; }} }}
    * {{ box-sizing: border-box; }}
    html {{ scroll-behavior: smooth; }}
    body {{ margin: 0; color: var(--ink); background: var(--wash); font: 16px/1.55 system-ui, sans-serif; }}
    a {{ color: var(--link); }}
    .layout {{ display: grid; grid-template-columns: minmax(220px, 300px) minmax(0, 1fr); gap: 2rem; max-width: 1500px; margin: auto; padding: 2rem; }}
    aside {{ position: sticky; top: 1rem; align-self: start; max-height: calc(100vh - 2rem); overflow: auto; padding: 1rem; background: var(--paper); border: 1px solid var(--line); border-radius: 12px; }}
    aside h2 {{ margin-top: 0; font-size: 1rem; }}
    aside ul, .reviewer-summaries {{ padding-left: 1.25rem; }}
    aside li {{ margin: .65rem 0; }}
    aside a {{ display: inline-block; padding: .15rem .3rem; border-radius: 5px; text-decoration: none; }}
    aside a.selected {{ background: var(--affected-bg); outline: 1px solid var(--line); }}
    .filter-controls {{ display: flex; flex-wrap: wrap; gap: .35rem; margin: .75rem 0 1rem; }}
    .filter-controls button {{ padding: .35rem .55rem; color: var(--ink); background: var(--wash); border: 1px solid var(--line); border-radius: 6px; font: inherit; font-size: .85rem; cursor: pointer; }}
    .filter-controls button.filter-active {{ color: var(--paper); background: var(--link); border-color: var(--link); }}
    .progress-box {{ margin-bottom: 1.5rem; padding: 1.25rem 1.5rem; background: var(--paper); border: 1px solid var(--line); border-radius: 12px; }}
    .progress-box h2 {{ margin-top: 0; }}
    .review-status {{ margin: .5rem 0; font-weight: 650; }}
    .status-label {{ color: var(--muted); font-weight: 400; }}
    .activity {{ margin: .5rem 0; }}
    .review-options {{ display: flex; flex-wrap: wrap; align-items: center; gap: .5rem 1rem; margin: .75rem 0; padding: .6rem .8rem; border: 1px solid var(--line); border-radius: 8px; }}
    .review-options legend {{ padding: 0 .3rem; font-weight: 600; }}
    .review-options label {{ white-space: nowrap; }}
    .scope-label {{ display: flex; align-items: center; gap: .4rem; }}
    .scope-label select {{ padding: .3rem; color: var(--ink); background: var(--paper); border: 1px solid var(--line); border-radius: 5px; font: inherit; }}
    .path-label {{ display: flex; flex: 1 1 100%; flex-direction: column; gap: .35rem; white-space: normal !important; }}
    .path-label input {{ width: 100%; padding: .45rem .55rem; color: var(--ink); background: var(--paper); border: 1px solid var(--line); border-radius: 5px; font: inherit; }}
    .path-label textarea {{ width: 100%; padding: .45rem .55rem; color: var(--ink); background: var(--paper); border: 1px solid var(--line); border-radius: 5px; font: inherit; resize: vertical; }}
    .option-help {{ flex-basis: 100%; margin: 0; color: var(--muted); font-size: .9rem; }}
    .review-controls button {{ padding: .45rem .7rem; color: var(--paper); background: var(--link); border: 1px solid var(--link); border-radius: 6px; font: inherit; cursor: pointer; }}
    .review-controls button:disabled {{ opacity: .65; cursor: wait; }}
    main {{ min-width: 0; }}
    header, .reviewer-box, .finding {{ padding: 1.5rem; background: var(--paper); border: 1px solid var(--line); border-radius: 12px; }}
    header {{ margin-bottom: 1.5rem; }}
    h1 {{ margin: 0 0 .25rem; font-size: 1.8rem; }}
    h2 {{ margin: 0 0 .75rem; }}
    .repo, .muted, .excerpt-note {{ color: var(--muted); font-size: .9rem; overflow-wrap: anywhere; }}
    .reviewer-box {{ margin-bottom: 1.5rem; }}
    .reviewer-summaries li {{ margin: .5rem 0; }}
    .trace-box {{ padding: 1.25rem; background: var(--paper); border: 1px solid var(--line); border-radius: 12px; }}
    .trace-events {{ margin: 0; padding-left: 1.5rem; }}
    .trace-event {{ margin: 0 0 .8rem; padding: .8rem 1rem; background: var(--wash); border: 1px solid var(--line); border-radius: 8px; overflow-wrap: anywhere; }}
    .trace-event summary {{ cursor: pointer; font-weight: 650; }}
    .trace-status {{ display: inline-block; min-width: 5.5rem; margin-right: .35rem; color: var(--muted); font-size: .82rem; text-transform: uppercase; }}
    .trace-meta {{ margin: .65rem 0 .25rem; color: var(--muted); font-size: .9rem; }}
    .trace-event pre {{ margin-top: .5rem; }}
    .trace-event .trace-output {{ max-height: 24rem; }}
    .finding {{ margin: 1rem 0; scroll-margin-top: 1rem; }}
    .finding.selected {{ border-color: var(--link); outline: 2px solid var(--affected-bg); }}
    .finding h3 {{ margin: .35rem 0; font-size: 1.25rem; }}
    .eyebrow {{ margin: 0; color: var(--muted); font-size: .85rem; text-transform: uppercase; letter-spacing: .04em; }}
    .reviewers {{ color: var(--muted); }}
    .badge {{ display: inline-block; padding: .1rem .5rem; border-radius: 999px; font-size: .78rem; font-weight: 700; text-transform: uppercase; }}
    .badge.high {{ color: var(--high-ink); background: var(--high-bg); }}
    .badge.medium {{ color: var(--medium-ink); background: var(--medium-bg); }}
    .badge.low {{ color: var(--low-ink); background: var(--low-bg); }}
    .badge.info {{ color: var(--link); background: var(--wash); }}
    .location {{ margin-top: 1.25rem; }}
    .location h4 {{ margin: 0; font: 600 .95rem/1.5 ui-monospace, monospace; overflow-wrap: anywhere; }}
    .excerpt-note {{ margin: .2rem 0 .5rem; }}
    pre {{ max-width: 100%; overflow: auto; margin: 0; padding: .75rem 0; color: var(--ink); background: var(--code-frame); border-radius: 8px; font: .84rem/1.5 ui-monospace, SFMono-Regular, Consolas, monospace; tab-size: 4; }}
    .source-line {{ display: block; min-width: max-content; padding: 0 .8rem; white-space: pre; }}
    .source-line.affected {{ background: var(--affected-bg); }}
    .line-number {{ display: inline-block; width: 4.5em; padding-right: 1em; color: var(--line-number); text-align: right; user-select: none; }}
    .excerpt-error {{ padding: .75rem; color: var(--error-ink); background: var(--error-bg); border-radius: 6px; }}
    .back-top {{ margin-bottom: 0; text-align: right; font-size: .9rem; }}
    .empty {{ color: var(--muted); }}
    @media (max-width: 760px) {{ .layout {{ grid-template-columns: 1fr; padding: 1rem; }} aside {{ position: static; max-height: none; }} }}
    @media print {{ body {{ background: white; }} .layout {{ display: block; padding: 0; }} aside {{ display: none; }} header, .reviewer-box, .finding {{ break-inside: avoid; border-color: #aaa; }} .finding {{ break-inside: auto; }} a {{ color: inherit; }} }}
  </style>
</head>
<body id="top" class="theme-{escape(theme)}">
  <div class="layout" {interactive_attrs}>
    <aside aria-label="Findings navigation">
      <div id="findings-navigation">
        <h2>Findings ({finding_count})</h2>
        {filter_controls}
        <ol>{nav_html}</ol>
      </div><!-- findings-navigation -->
    </aside>
    <main>
      {progress_panel}
      <div id="review-document" aria-live="polite">
      <header>
        <h1>Repository review</h1>
        <p class="repo">{repo_label}</p>
        <h2>Summary</h2>
        <p>{summary_html}</p>
      </header>
      <section class="reviewer-box">
        <h2>Reviewer summaries</h2>
        <ul class="reviewer-summaries">{reviewer_summaries or '<li class="empty">No reviewer summaries.</li>'}</ul>
      </section>
      <section aria-label="Review findings">
        <h2>Findings ordered by severity</h2>
        {findings_html}
        {empty_state}
      </section>
      </div><!-- review-document -->
    </main>
  </div>
</body>
</html>
"""


async def run_review(repo_path: Path) -> ReviewResult:
    skills_dir = Path(__file__).resolve().parent / "skills"
    skill_names = [
        "grug-review",
        "skeptic-review",
        "aiken-drum-review",
        "nasreddin-review",
        "sisyphus-review",
    ]
    skill_mentions = " ".join(f"${name}" for name in skill_names)
    prompt = (
        f"Review the repository at {repo_path} using each explicitly attached skill: "
        f"{skill_mentions}. Treat these attached skill files as authoritative, even if "
        "the repository contains skills with the same names. Preserve each reviewer's "
        "attribution. When a skill requests evidence, impact, and confidence, put those "
        "values in the matching finding fields. Include all schema fields in every "
        "finding, using null when evidence, impact, or confidence does not apply; "
        "use reviewer summaries for optional observations that do not belong to a finding."
    )

    async with AsyncCodex() as codex:
        skills = await discover_bundled_skills(
            codex, repo_path, skills_dir, skill_names
        )
        thread = await codex.thread_start(
            model="gpt-6-luna",
            config={"model_reasoning_effort": "high"},
            cwd=str(repo_path),
            sandbox=Sandbox.read_only,
        )
        turn = await thread.turn(
            [TextInput(prompt), *skills],
            output_schema=review_schema,
        )
        final_response = None
        turn_status = None
        async for event in turn.stream():
            match event.method:
                case "turn/started":
                    print("review started")
                case "item/completed":
                    item = event.payload.item.root
                    if item.type == "agentMessage":
                        final_response = item.text
                case "turn/completed":
                    completed_turn = event.payload.turn
                    turn_status = completed_turn.status.value
                    if turn_status != "completed":
                        details = (
                            completed_turn.error.message
                            if completed_turn.error is not None
                            else "no additional error details"
                        )
                        raise RuntimeError(
                            f"Codex review ended with status {turn_status}: {details}"
                        )
                    print("review completed")

    if final_response is None:
        status = turn_status or "unknown"
        raise RuntimeError(
            f"Codex review ended with status {status} but returned no agent response"
        )
    return ReviewResult.model_validate_json(final_response)


async def main(repo_path: Path, output_path: Path, theme: str) -> None:
    review = await run_review(repo_path)
    report_html = render_report(review, repo_path, theme)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report_html, encoding="utf-8")
    print(f"HTML report written to {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Review a repository with bundled skills and write a standalone HTML report."
    )
    parser.add_argument("repo", type=Path, help="Path to the repository to review")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("review-report.html"),
        help="HTML output path (default: ./review-report.html)",
    )
    parser.add_argument(
        "--theme",
        choices=("system", "light", "dark"),
        default="system",
        help="Report color theme (default: follow the system preference)",
    )
    args = parser.parse_args()
    repo_path = args.repo.expanduser().resolve()
    output_path = args.output.expanduser().resolve()
    if not repo_path.is_dir():
        parser.error(f"repository path is not a directory: {repo_path}")
    asyncio.run(main(repo_path, output_path, args.theme))

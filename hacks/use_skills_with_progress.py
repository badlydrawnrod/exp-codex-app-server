import argparse
import asyncio
import sys
import time
from html import escape
from pathlib import Path
from typing import Literal

from openai_codex import AsyncCodex, Sandbox, TextInput
from pydantic import BaseModel, ConfigDict
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, guess_lexer_for_filename
from pygments.util import ClassNotFound
from skill_discovery import discover_bundled_skills


class ReviewModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SourceLocation(ReviewModel):
    path: str
    side: Literal["base", "head"]
    start_line: int | None
    end_line: int | None


class Finding(ReviewModel):
    title: str
    severity: Literal["info", "low", "medium", "high"]
    description: str
    recommendation: str
    reviewers: list[str]
    locations: list[SourceLocation]


class ReviewerSummary(ReviewModel):
    reviewer: str
    summary: str


class ReviewResult(ReviewModel):
    summary: str
    reviewer_summaries: list[ReviewerSummary]
    findings: list[Finding]


review_schema = ReviewResult.model_json_schema()
SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2, "info": 3}
PROGRESS_INTERVAL_SECONDS = 15


def progress(message: str) -> None:
    print(f"[review] {message}", file=sys.stderr, flush=True)


async def stream_events_with_heartbeat(turn):
    """Yield turn events and report periodically while the server is quiet."""
    events = turn.stream()
    next_event = asyncio.create_task(anext(events))
    started_at = time.monotonic()
    try:
        while True:
            done, _ = await asyncio.wait(
                {next_event}, timeout=PROGRESS_INTERVAL_SECONDS
            )
            if not done:
                elapsed = int(time.monotonic() - started_at)
                progress(f"Still waiting for review activity ({elapsed}s elapsed).")
                continue

            try:
                event = next_event.result()
            except StopAsyncIteration:
                return

            yield event
            next_event = asyncio.create_task(anext(events))
    finally:
        if not next_event.done():
            next_event.cancel()
            try:
                await next_event
            except asyncio.CancelledError:
                pass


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
        lexer = guess_lexer_for_filename(location.path, excerpt_text)
    except ClassNotFound:
        lexer = TextLexer()
    formatter = HtmlFormatter(nowrap=True, style="monokai")
    highlighted_lines = highlight(excerpt_text, lexer, formatter).split("\n")
    while len(highlighted_lines) > len(excerpt_lines) and highlighted_lines[-1] == "":
        highlighted_lines.pop()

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


def render_report(review: ReviewResult, repo_path: Path, theme: str) -> str:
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

        nav_items.append(
            f'<li><a href="#{finding_id}"><span class="badge {severity}">{severity}</span> '
            f"{title}</a></li>"
        )
        finding_sections.append(
            f'<article class="finding" id="{finding_id}">'
            f'<p class="eyebrow"><span class="badge {severity}">{severity}</span> '
            f"Finding {index}</p>"
            f"<h3>{title}</h3>"
            f'<p class="reviewers"><strong>Reviewers:</strong> {reviewers}</p>'
            f"<p>{escape(finding.description)}</p>"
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

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Repository review</title>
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
    aside a {{ text-decoration: none; }}
    main {{ min-width: 0; }}
    header, .reviewer-box, .finding {{ padding: 1.5rem; background: var(--paper); border: 1px solid var(--line); border-radius: 12px; }}
    header {{ margin-bottom: 1.5rem; }}
    h1 {{ margin: 0 0 .25rem; font-size: 1.8rem; }}
    h2 {{ margin: 0 0 .75rem; }}
    .repo, .muted, .excerpt-note {{ color: var(--muted); font-size: .9rem; overflow-wrap: anywhere; }}
    .reviewer-box {{ margin-bottom: 1.5rem; }}
    .reviewer-summaries li {{ margin: .5rem 0; }}
    .finding {{ margin: 1rem 0; scroll-margin-top: 1rem; }}
    .finding h3 {{ margin: .35rem 0; font-size: 1.25rem; }}
    .eyebrow {{ margin: 0; color: var(--muted); font-size: .85rem; text-transform: uppercase; letter-spacing: .04em; }}
    .reviewers {{ color: var(--muted); }}
    .badge {{ display: inline-block; padding: .1rem .5rem; border-radius: 999px; font-size: .78rem; font-weight: 700; text-transform: uppercase; }}
    .badge.high {{ color: var(--high-ink); background: var(--high-bg); }}
    .badge.medium {{ color: var(--medium-ink); background: var(--medium-bg); }}
    .badge.low {{ color: var(--low-ink); background: var(--low-bg); }}
    .badge.info {{ color: var(--link); background: var(--affected-bg); }}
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
  <div class="layout">
    <aside aria-label="Findings navigation">
      <h2>Findings ({len(findings)})</h2>
      <ol>{nav_html}</ol>
    </aside>
    <main>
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
      </section>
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
        "nasreddin-review",
        "sisyphus-review",
    ]
    skill_mentions = " ".join(f"${name}" for name in skill_names)
    prompt = (
        f"Review the repository at {repo_path} using each skill independently: "
        f"{skill_mentions}. Treat the attached skill files as authoritative, even if the repository "
        "contains skills with the same names. Return only the requested structured "
        "review result."
    )

    async with AsyncCodex() as codex:
        progress(f"Discovering bundled skills in {skills_dir}.")
        skills = await discover_bundled_skills(
            codex, repo_path, skills_dir, skill_names
        )
        progress(f"Discovered bundled skills: {', '.join(skill_names)}.")
        progress(f"Starting Codex session for {repo_path}.")
        thread = await codex.thread_start(
            model="gpt-6-luna",
            config={"model_reasoning_effort": "high"},
            cwd=str(repo_path),
            sandbox=Sandbox.read_only,
        )
        progress("Submitting the review request.")
        turn = await thread.turn(
            [TextInput(prompt), *skills],
            output_schema=review_schema,
        )
        progress("Review is running; live activity will appear here.")
        final_response = None
        reported_response_stream = False
        async for event in stream_events_with_heartbeat(turn):
            match event.method:
                case "turn/started":
                    progress("Codex turn started.")
                case "item/agentMessage/delta":
                    if not reported_response_stream:
                        progress("Receiving the structured review response.")
                        reported_response_stream = True
                case "item/started":
                    item = event.payload.item.root
                    item_type = item.type
                    activity = {
                        "commandExecution": "Inspecting repository files",
                        "agentMessage": "Preparing the structured review",
                        "webSearch": "Searching for review context",
                        "mcpToolCall": "Using a connected tool",
                    }.get(item_type, f"Working on {item_type}")
                    progress(f"{activity}.")
                case "item/completed":
                    item = event.payload.item.root
                    if item.type == "agentMessage":
                        final_response = item.text
                        progress("Structured review response received.")
                    elif item.type == "commandExecution":
                        progress("Repository inspection step finished.")
                case "turn/completed":
                    status = event.payload.turn.status.value
                    progress(f"Codex turn finished ({status}).")

    if final_response is None:
        raise RuntimeError("No final response")
    return ReviewResult.model_validate_json(final_response)


async def main(repo_path: Path, output_path: Path, theme: str) -> None:
    progress("Preparing the repository review.")
    review = await run_review(repo_path)
    progress("Building the standalone HTML report.")
    report_html = render_report(review, repo_path, theme)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report_html, encoding="utf-8")
    progress(f"HTML report written to {output_path}.")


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

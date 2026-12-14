"""Serve the review report and connect it to the asynchronous Codex experiment."""

import argparse
import asyncio
import json
import sys
import time
import uuid
from dataclasses import dataclass, field
from html import escape
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.types import Receive, Scope, Send

from exp_codex_app_server.review_contract import ReviewResult
from exp_codex_app_server.review_operation import ReviewInterrupted, ReviewScope, run_review

HACKS_DIR = Path(__file__).resolve().parent
REPO_ROOT = HACKS_DIR.parent

# Add the experiment directory so the server can import the Codex adapter and renderer.
sys.path.insert(0, str(HACKS_DIR))
from use_skills_html_highlighted import (  # noqa: E402
    render_report,
)
from codex_reviewer import CodexReviewer  # noqa: E402


class ReviewStartRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    reviewers: dict[str, bool] = Field(
        default_factory=lambda: {
            "grug": True,
            "skeptic": True,
            "aiken": False,
            "nasreddin": False,
            "sisyphus": False,
            "productionization": False,
            "emergingPatterns": False,
        }
    )
    reviewScope: ReviewScope = "repository"
    repoPath: str | None = None
    guidance: str = Field(default="", max_length=4000)


@dataclass
class ReviewSession:
    id: str
    reviewers: list[str]
    scope: ReviewScope
    guidance: str = ""
    repo_path: Path | None = None
    started_at: float = field(default_factory=time.monotonic)
    queue: asyncio.Queue[tuple[str, object]] = field(default_factory=asyncio.Queue)
    trace_items: dict[int, dict[str, object]] = field(default_factory=dict)
    trace_order: list[int] = field(default_factory=list)
    trace_item_ids: dict[str, int] = field(default_factory=dict)
    trace_output: dict[int, str] = field(default_factory=dict)
    next_trace_id: int = 0
    task: asyncio.Task[ReviewResult] | None = None

    async def finish(self, app: FastAPI) -> None:
        if self.task is not None and not self.task.done():
            if not self.task.cancelling():
                self.task.cancel()
            # A disconnected request can itself be cancelled. Do not pass a
            # second cancellation through to the review while it cleans up.
            await asyncio.wait([self.task])
        if app.state.active_review is self:
            app.state.active_review = None


class ReviewStream(StreamingResponse):
    """Cover disconnects while sending headers or a yielded patch."""

    def __init__(self, session: ReviewSession, repo_path: Path, app: FastAPI):
        self.session = session
        self.app = app
        self.events = review_events(session, repo_path, app)
        super().__init__(
            self.events,
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            await self.events.aclose()
            # The generator might never have started or its cleanup was
            # interrupted by the response's disconnect listener.
            await self.session.finish(self.app)


def create_app(
    repo_path: Path = REPO_ROOT,
    theme: str = "system",
) -> FastAPI:
    resolved_repo = repo_path.expanduser().resolve()
    empty_review = ReviewResult(
        summary="Start a review to see its validated summary and findings here.",
        reviewer_summaries=[],
        findings=[],
    )
    app = FastAPI(title="Interactive review report")
    app.mount(
        "/static",
        StaticFiles(directory=HACKS_DIR / "static"),
        name="static",
    )
    app.state.active_review = None
    app.state.theme = theme

    @app.get("/", response_class=HTMLResponse)
    def report() -> str:
        return render_report(empty_review, resolved_repo, theme, interactive=True)

    @app.post("/reviews")
    async def start_review(request: Request) -> StreamingResponse:
        try:
            selection = ReviewStartRequest.model_validate(await request.json())
        except (ValidationError, ValueError) as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        reviewer_signals = {
            "grug-review": selection.reviewers.get("grug", False),
            "skeptic-review": selection.reviewers.get("skeptic", False),
            "aiken-drum-review": selection.reviewers.get("aiken", False),
            "nasreddin-review": selection.reviewers.get("nasreddin", False),
            "sisyphus-review": selection.reviewers.get("sisyphus", False),
            "productionization-review": selection.reviewers.get(
                "productionization", False
            ),
            "emerging-patterns-review": selection.reviewers.get("emergingPatterns", False),
        }
        reviewers = [name for name, selected in reviewer_signals.items() if selected]
        if not reviewers:
            raise HTTPException(status_code=422, detail="Select at least one reviewer")
        try:
            target_repo = resolve_review_path(selection.repoPath, resolved_repo)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        if app.state.active_review is not None:
            raise HTTPException(status_code=409, detail="A review is already running")

        session = ReviewSession(
            id=uuid.uuid4().hex,
            reviewers=reviewers,
            scope=selection.reviewScope,
            repo_path=target_repo,
            guidance=selection.guidance,
        )
        # No await occurs between checking and assigning: one event-loop request wins.
        app.state.active_review = session
        return ReviewStream(session, target_repo, app)

    @app.post("/reviews/{review_id}/cancel")
    async def cancel_review(review_id: str) -> dict[str, str]:
        session: ReviewSession | None = app.state.active_review
        if session is None or session.id != review_id:
            raise HTTPException(status_code=404, detail="No matching active review")
        task = session.task
        if task is None or task.done():
            raise HTTPException(status_code=409, detail="No pending review to cancel")
        if not task.cancelling():
            task.cancel()
        return {"status": "cancellation requested"}

    return app


def resolve_review_path(value: str | None, default: Path) -> Path:
    if value is None:
        return default
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Enter a repository or directory path")
    try:
        path = Path(cleaned).expanduser().resolve()
    except (OSError, RuntimeError, ValueError) as error:
        raise ValueError(f"Could not resolve path: {error}") from error
    if not path.is_dir():
        raise ValueError(f"Repository path is not a directory: {path}")
    return path


async def review_events(
    session: ReviewSession, repo_path: Path, app: FastAPI
):
    target_repo = session.repo_path or repo_path

    async def on_activity(message: str) -> None:
        await session.queue.put(("activity", message))

    async def on_trace(event: dict[str, object]) -> None:
        await session.queue.put(("trace", event))

    def finished(task: asyncio.Task[ReviewResult]) -> None:
        # A task cancelled before its first instruction never runs a finally block.
        try:
            result = task.result()
        except (asyncio.CancelledError, ReviewInterrupted):
            session.queue.put_nowait(("cancelled", None))
        except Exception as error:
            session.queue.put_nowait(("error", str(error)))
        else:
            session.queue.put_nowait(("complete", result))

    task = asyncio.create_task(
        run_review(
            CodexReviewer(on_trace=on_trace),
            repo_path=target_repo,
            lenses=session.reviewers,
            scope=session.scope,
            guidance=session.guidance,
            on_activity=on_activity,
        )
    )
    session.task = task
    task.add_done_callback(finished)
    try:
        starting_activity = f"Starting review in {target_repo}"
        yield patch_signals(
            status="running", elapsedSeconds=0, activity=starting_activity
        )
        yield patch_elements(
            "#review-status", status_panel("running", starting_activity, 0)
        )
        yield patch_elements("#review-controls", controls(session.id, running=True))
        yield patch_elements("#review-document", trace_document(target_repo))
        while True:
            try:
                kind, payload = await asyncio.wait_for(session.queue.get(), timeout=1)
            except TimeoutError:
                elapsed = int(time.monotonic() - session.started_at)
                yield patch_signals(elapsedSeconds=elapsed)
                continue
            elapsed = int(time.monotonic() - session.started_at)

            if kind == "activity":
                message = str(payload)
                yield patch_signals(activity=message, elapsedSeconds=elapsed)
                yield patch_elements(
                    "#review-status",
                    status_panel("running", message, elapsed),
                )
            elif kind == "trace":
                trace_event = payload
                if isinstance(trace_event, dict):
                    trace_kind = trace_event.get("kind")
                    if trace_kind == "item":
                        item_id = str(trace_event.get("item_id", ""))
                        trace_id = session.trace_item_ids.get(item_id)
                        if trace_event.get("status") == "running" or trace_id is None:
                            trace_id = session.next_trace_id
                            session.next_trace_id += 1
                            session.trace_item_ids[item_id] = trace_id
                            session.trace_order.append(trace_id)
                        session.trace_items[trace_id] = dict(trace_event)
                        session.trace_items[trace_id]["trace_id"] = trace_id
                        if trace_event.get("status") == "completed":
                            output = str(trace_event.get("output", ""))
                            session.trace_output[trace_id] = output[-MAX_TRACE_OUTPUT_CHARS:]
                            session.trace_items[trace_id]["output"] = session.trace_output[trace_id]
                        yield patch_elements(
                            "#review-events", render_trace_items(session)
                        )
                    elif trace_kind == "output_delta":
                        item_id = str(trace_event.get("item_id", ""))
                        trace_id = session.trace_item_ids.get(item_id)
                        if trace_id is not None:
                            output = session.trace_output.get(trace_id, "")
                            output += str(trace_event.get("text", ""))
                            if len(output) > MAX_TRACE_OUTPUT_CHARS:
                                output = "… earlier output omitted …\n" + output[-MAX_TRACE_OUTPUT_CHARS:]
                            session.trace_output[trace_id] = output
                            if trace_id in session.trace_order[-MAX_VISIBLE_TRACE_ITEMS:]:
                                yield patch_elements(
                                    f"#trace-output-{trace_id}",
                                    trace_output_html(output, trace_id),
                                )
            elif kind == "complete":
                review = payload
                navigation, report_document = render_report_parts(
                    review, target_repo, app.state.theme
                )
                counts = severity_counts(review)
                yield patch_signals(
                    status="complete",
                    elapsedSeconds=elapsed,
                    activity="Review complete; validated findings are ready",
                    severity="all",
                    selectedFinding="",
                    findingCounts=counts,
                )
                yield patch_elements(
                    "#review-status",
                    status_panel("complete", "Review complete", elapsed),
                )
                yield patch_elements("#review-controls", controls(session.id, running=False))
                yield patch_elements("#findings-navigation", navigation)
                yield patch_elements("#review-document", report_document)
                return
            elif kind == "cancelled":
                empty_review = ReviewResult(
                    summary="", reviewer_summaries=[], findings=[]
                )
                navigation, _ = render_report_parts(empty_review, target_repo, app.state.theme)
                yield patch_signals(
                    status="cancelled",
                    activity="Review cancelled",
                    severity="all",
                    selectedFinding="",
                    findingCounts=severity_counts(empty_review),
                )
                yield patch_elements(
                    "#review-status",
                    status_panel("cancelled", "Review cancelled", elapsed),
                )
                yield patch_elements("#review-controls", controls(session.id, running=False))
                yield patch_elements("#findings-navigation", navigation)
                yield patch_elements(
                    "#review-document",
                    terminal_report_document(
                        "Review cancelled",
                        "The review was interrupted before a validated result was available.",
                        target_repo,
                    ),
                )
                return
            else:
                message = str(payload) or "Review failed; see server logs for details"
                empty_review = ReviewResult(
                    summary="", reviewer_summaries=[], findings=[]
                )
                navigation, _ = render_report_parts(empty_review, target_repo, app.state.theme)
                yield patch_signals(
                    status="failed",
                    activity=message,
                    severity="all",
                    selectedFinding="",
                    findingCounts=severity_counts(empty_review),
                )
                yield patch_elements(
                    "#review-status", status_panel("failed", "Review failed", elapsed)
                )
                yield patch_elements("#review-controls", controls(session.id, running=False))
                yield patch_elements("#findings-navigation", navigation)
                yield patch_elements(
                    "#review-document",
                    terminal_report_document("Review failed", message, target_repo),
                )
                return
    finally:
        await session.finish(app)


def patch_signals(**signals: object) -> str:
    payload = json.dumps(signals, separators=(",", ":"))
    return f"event: datastar-patch-signals\ndata: signals {payload}\n\n"


MAX_VISIBLE_TRACE_ITEMS = 100
MAX_TRACE_OUTPUT_CHARS = 20_000


def patch_elements(selector: str, html: str, mode: str = "outer") -> str:
    lines = [
        "event: datastar-patch-elements",
        f"data: selector {selector}",
        f"data: mode {mode}",
    ]
    lines.extend(f"data: elements {line}" for line in html.splitlines())
    return "\n".join(lines) + "\n\n"


def trace_document(repo_path: Path) -> str:
    return (
        '<div id="review-document" aria-live="polite">'
        '<header><h1>Live review activity</h1>'
        f'<p class="repo">{escape(str(repo_path))}</p>'
        '<p class="muted">Tool calls and their output appear here as the review runs.</p></header>'
        '<section class="trace-box"><ol id="review-events" class="trace-events">'
        '<li class="empty">Waiting for Codex events…</li>'
        '</ol></section></div><!-- review-document -->'
    )


def render_trace_items(session: ReviewSession) -> str:
    visible_ids = session.trace_order[-MAX_VISIBLE_TRACE_ITEMS:]
    cards = "".join(
        render_trace_item(session.trace_items[trace_id], trace_id)
        for trace_id in visible_ids
        if trace_id in session.trace_items
    )
    if not cards:
        cards = '<li class="empty">Waiting for Codex events…</li>'
    return f'<ol id="review-events" class="trace-events">{cards}</ol>'


def render_trace_item(item: dict[str, object], trace_id: int) -> str:
    item_type = str(item.get("type", "Codex event"))
    status = str(item.get("status", "running"))
    if item_type == "commandExecution":
        title = f"Command: {item.get('command', '')}"
        details = f'<p class="trace-meta">Working directory: <code>{escape(str(item.get("cwd", "")))}</code></p>'
    elif item_type == "mcpToolCall":
        title = f"Tool: {item.get('tool', 'MCP tool')}"
        details = trace_pre("Arguments", str(item.get("arguments", "")))
    elif item_type == "dynamicToolCall":
        title = f"Tool: {item.get('tool', 'Dynamic tool')}"
        details = trace_pre("Arguments", str(item.get("arguments", "")))
    elif item_type == "webSearch":
        title = f"Web search: {item.get('query', '')}"
        details = ""
    elif item_type == "fileChange":
        title = "File change"
        details = ""
    elif item_type == "agentMessage":
        title = "Preparing structured review result"
        details = ""
    else:
        title = f"Codex activity: {item_type}"
        details = ""
    output = str(item.get("output", ""))
    if output:
        details += trace_output_html(output, trace_id)
    elif item_type in ("commandExecution", "mcpToolCall", "dynamicToolCall", "webSearch", "fileChange"):
        details += trace_output_html("", trace_id)
    exit_code = item.get("exit_code")
    result_label = f" · exit {exit_code}" if exit_code is not None else ""
    return (
        '<li class="trace-event">'
        f'<details {"open" if status == "running" else ""}>'
        f'<summary><span class="trace-status">{escape(status)}</span> '
        f'{escape(title)}<span class="status-label">{escape(result_label)}</span></summary>'
        f'{details}</details></li>'
    )


def trace_pre(label: str, value: str) -> str:
    if not value:
        return ""
    return f'<p class="trace-meta"><strong>{escape(label)}</strong></p><pre><code>{escape(value)}</code></pre>'


def trace_output_html(value: str, trace_id: int | None = None) -> str:
    output = value[-MAX_TRACE_OUTPUT_CHARS:]
    if value and len(value) > MAX_TRACE_OUTPUT_CHARS:
        output = "… earlier output omitted …\n" + output
    element_id = f' id="trace-output-{trace_id}"' if trace_id is not None else ""
    return f'<pre class="trace-output"{element_id}><code>{escape(output) or "(no output)"}</code></pre>'


def status_panel(status: str, label: str, elapsed: int) -> str:
    return (
        '<div id="review-status" class="review-status" role="status">'
        f'<strong>{escape(label)}</strong> · '
        f'<span data-text="$elapsedSeconds">{elapsed}</span>s elapsed'
        f'<span class="status-label"> ({escape(status)})</span></div>'
    )


def controls(review_id: str, running: bool) -> str:
    if running:
        button = (
            '<button type="button" disabled>Review running…</button> '
            '<button type="button" data-on:click="@post(\'/reviews/'
            f'{escape(review_id)}/cancel\')">Cancel review</button>'
        )
    else:
        button = (
            '<button type="button" data-on:click="@post(\'/reviews\')">'
            'Start review</button>'
        )
    return f'<div id="review-controls" class="review-controls">{button}</div>'


def severity_counts(review: ReviewResult) -> dict[str, int]:
    return {
        "all": len(review.findings),
        **{
            severity: sum(finding.severity == severity for finding in review.findings)
            for severity in ("high", "medium", "low", "info")
        },
    }


def render_report_parts(
    review: ReviewResult, repo_path: Path, theme: str
) -> tuple[str, str]:
    """Render live data through the shared report and navigation template."""
    page = render_report(review, repo_path, theme, interactive=True)
    navigation_start = '<div id="findings-navigation">'
    navigation_end = "</div><!-- findings-navigation -->"
    document_start = '<div id="review-document" aria-live="polite">'
    document_end = "</div><!-- review-document -->"

    navigation_body = page.split(navigation_start, 1)[1].split(navigation_end, 1)[0]
    document_body = page.split(document_start, 1)[1].split(document_end, 1)[0]
    navigation = f"{navigation_start}{navigation_body}{navigation_end}"
    report_document = f"{document_start}{document_body}{document_end}"
    return navigation, report_document


def terminal_report_document(title: str, summary: str, repo_path: Path) -> str:
    return (
        '<div id="review-document" aria-live="polite">'
        '<header><h1>Repository review</h1>'
        f'<p class="repo">{escape(str(repo_path))}</p>'
        f'<h2>{escape(title)}</h2><p role="alert">{escape(summary)}</p></header>'
        '<section class="reviewer-box"><h2>Reviewer summaries</h2>'
        '<p class="empty">No validated reviewer summaries are available.</p></section>'
        '<section aria-label="Review findings"><h2>Findings ordered by severity</h2>'
        '<p class="empty">No validated findings are available.</p></section>'
        '</div><!-- review-document -->'
    )


app = create_app()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Serve an interactive Codex review report over HTTP."
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=REPO_ROOT,
        help="Repository used to render source excerpts (default: this checkout)",
    )
    parser.add_argument(
        "--theme",
        choices=("system", "light", "dark"),
        default="system",
        help="Report color theme (default: follow the system preference)",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind address (default: loopback only)",
    )
    parser.add_argument("--port", type=int, default=8000, help="Port (default: 8000)")
    args = parser.parse_args()

    repo_path = args.repo.expanduser().resolve()
    if not repo_path.is_dir():
        parser.error(f"repository path is not a directory: {repo_path}")

    uvicorn.run(
        create_app(repo_path, args.theme),
        host=args.host,
        port=args.port,
    )


if __name__ == "__main__":
    main()

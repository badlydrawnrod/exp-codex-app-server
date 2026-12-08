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
from typing import Literal

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError

HACKS_DIR = Path(__file__).resolve().parent
REPO_ROOT = HACKS_DIR.parent

# The existing report is an exploratory script rather than an importable package.
# Add its directory so this server can reuse its schema and renderer directly.
sys.path.insert(0, str(HACKS_DIR))
from use_skills_html_highlighted import (  # noqa: E402
    ReviewResult,
    render_report,
)
from review_operation import (  # noqa: E402
    ReviewInterrupted,
    ReviewerName,
    ReviewScope,
    run_review,
)


class ReviewStartRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    reviewers: dict[str, bool] = Field(
        default_factory=lambda: {"grug": True, "skeptic": True}
    )
    reviewScope: Literal["repository", "current_changes"] = "repository"
    repoPath: str | None = None


@dataclass
class ReviewSession:
    id: str
    reviewers: list[ReviewerName]
    scope: ReviewScope
    repo_path: Path | None = None
    started_at: float = field(default_factory=time.monotonic)
    queue: asyncio.Queue[tuple[str, object]] = field(default_factory=asyncio.Queue)
    turn: object | None = None
    cancel_requested: bool = False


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
        )
        # No await occurs between checking and assigning: one event-loop request wins.
        app.state.active_review = session
        return StreamingResponse(
            review_events(session, target_repo, app),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.post("/reviews/{review_id}/cancel")
    async def cancel_review(review_id: str) -> dict[str, str]:
        session: ReviewSession | None = app.state.active_review
        if session is None or session.id != review_id:
            raise HTTPException(status_code=404, detail="No matching active review")
        session.cancel_requested = True
        if session.turn is not None:
            await session.turn.interrupt()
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

    async def on_turn(turn: object) -> None:
        session.turn = turn
        if session.cancel_requested:
            await turn.interrupt()

    async def execute() -> None:
        try:
            result = await run_review(
                target_repo, session.reviewers, session.scope, on_activity, on_turn
            )
            await session.queue.put(("complete", result))
        except ReviewInterrupted as error:
            await session.queue.put(("cancelled", str(error)))
        except Exception as error:
            await session.queue.put(("error", str(error)))

    task = asyncio.create_task(execute())
    stream_terminal = False
    try:
        yield patch_signals(status="running", elapsedSeconds=0, activity="Starting review")
        yield patch_elements("#review-status", status_panel("running", "Review running", 0))
        yield patch_elements("#review-controls", controls(session.id, running=True))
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
            elif kind == "complete":
                stream_terminal = True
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
                stream_terminal = True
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
                stream_terminal = True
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
        # A dropped SSE connection abandons this review. Interrupt the SDK
        # turn before cancelling its consumer so it does not keep running
        # after the page has gone away. It may have completed while its final
        # queue item was waiting to be rendered; interrupt is best-effort then.
        if (
            not stream_terminal
            and session.turn is not None
            and not session.cancel_requested
        ):
            try:
                await session.turn.interrupt()
            except Exception:
                pass
        if not task.done():
            task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        if app.state.active_review is session:
            app.state.active_review = None


def patch_signals(**signals: object) -> str:
    payload = json.dumps(signals, separators=(",", ":"))
    return f"event: datastar-patch-signals\ndata: signals {payload}\n\n"


def patch_elements(selector: str, html: str) -> str:
    lines = [
        "event: datastar-patch-elements",
        f"data: selector {selector}",
        "data: mode outer",
    ]
    lines.extend(f"data: elements {line}" for line in html.splitlines())
    return "\n".join(lines) + "\n\n"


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
            for severity in ("high", "medium", "low")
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

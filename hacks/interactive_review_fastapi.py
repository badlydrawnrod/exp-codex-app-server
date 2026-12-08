"""Serve the existing review report renderer with a checked-in sample result."""

import argparse
import asyncio
import json
import sys
import time
from html import escape
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

HACKS_DIR = Path(__file__).resolve().parent
REPO_ROOT = HACKS_DIR.parent
SAMPLE_REVIEW = HACKS_DIR / "sample_review.json"

# The existing report is an exploratory script rather than an importable package.
# Add its directory so this server can reuse its schema and renderer directly.
sys.path.insert(0, str(HACKS_DIR))
from use_skills_html_highlighted import ReviewResult, render_report  # noqa: E402


def load_review(path: Path) -> ReviewResult:
    return ReviewResult.model_validate(json.loads(path.read_text(encoding="utf-8")))


def create_app(
    repo_path: Path = REPO_ROOT,
    review_path: Path = SAMPLE_REVIEW,
    theme: str = "system",
) -> FastAPI:
    review = load_review(review_path)
    resolved_repo = repo_path.expanduser().resolve()
    app = FastAPI(title="Interactive review report")
    app.mount(
        "/static",
        StaticFiles(directory=HACKS_DIR / "static"),
        name="static",
    )

    @app.get("/", response_class=HTMLResponse)
    def report() -> str:
        return render_report(review, resolved_repo, theme, interactive=True)

    @app.get("/events")
    async def simulated_review_events() -> StreamingResponse:
        """Stream a short, deterministic review lifecycle over Datastar SSE."""

        async def events():
            started_at = time.monotonic()
            timeline = (
                ("starting", "Starting the simulated review", "Review coordinator started"),
                ("running", "Reviewers are inspecting the repository", "Grug reviewer is checking the changed code"),
                ("running", "Reviewers are inspecting the repository", "Skeptic reviewer is checking for missed edge cases"),
                ("finalizing", "Combining reviewer results", "Coordinator is validating the structured sample result"),
            )
            for status, label, activity in timeline:
                if status != "starting":
                    await asyncio.sleep(1)
                elapsed = int(time.monotonic() - started_at)
                yield patch_signals(
                    status=status,
                    elapsedSeconds=elapsed,
                    activity=activity,
                )
                yield patch_elements(
                    "#review-status",
                    status_panel(status, label, elapsed),
                )
                yield patch_elements(
                    "#review-controls",
                    controls(running=True),
                )

            await asyncio.sleep(1)
            elapsed = int(time.monotonic() - started_at)
            yield patch_signals(
                status="complete",
                elapsedSeconds=elapsed,
                activity="Simulated review complete; validated sample findings are ready",
            )
            yield patch_elements(
                "#review-status",
                status_panel("complete", "Review complete", elapsed),
            )
            yield patch_elements("#review-controls", controls(running=False))
            yield patch_elements("#review-results", render_results(review))

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return app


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
        f'<strong>{escape(label)}</strong> · {elapsed}s elapsed'
        f'<span class="status-label"> ({escape(status)})</span></div>'
    )


def controls(running: bool) -> str:
    if running:
        button = '<button type="button" disabled>Simulated review running…</button>'
    else:
        button = (
            '<button type="button" data-on:click="@get(\'/events\')">'
            'Start simulated review</button>'
        )
    return f'<div id="review-controls" class="review-controls">{button}</div>'


def render_results(review: ReviewResult) -> str:
    findings = "".join(
        '<li><span class="badge '
        f'{escape(finding.severity)}">{escape(finding.severity)}</span> '
        f"<strong>{escape(finding.title)}</strong>: "
        f"{escape(finding.description)}</li>"
        for finding in review.findings
    ) or '<li class="empty">No findings.</li>'
    return (
        '<section id="review-results" class="review-results" aria-live="polite">'
        '<h2>Simulated review results</h2>'
        f"<p>{escape(review.summary)}</p><ul>{findings}</ul></section>"
    )


app = create_app()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Serve a sample structured review report over HTTP."
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=REPO_ROOT,
        help="Repository used to render source excerpts (default: this checkout)",
    )
    parser.add_argument(
        "--review",
        type=Path,
        default=SAMPLE_REVIEW,
        help="Structured ReviewResult JSON (default: the checked-in sample)",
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

    review_path = args.review.expanduser().resolve()
    if not review_path.is_file():
        parser.error(f"review JSON file does not exist: {review_path}")
    repo_path = args.repo.expanduser().resolve()
    if not repo_path.is_dir():
        parser.error(f"repository path is not a directory: {repo_path}")

    uvicorn.run(
        create_app(repo_path, review_path, args.theme),
        host=args.host,
        port=args.port,
    )


if __name__ == "__main__":
    main()

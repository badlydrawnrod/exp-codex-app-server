"""Serve the existing review report renderer with a checked-in sample result."""

import argparse
import json
import sys
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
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

    return app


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

"""Compare combined and independent reviewer threads with JSON output."""

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import Literal

from codex_reviewer import DEFAULT_LENSES, LENSES, CodexReviewer
from exp_codex_app_server.review_operation import ReviewScope, run_review

logger = logging.getLogger("review_threads_json")
ExecutionMode = Literal["together", "separate"]


async def perform_run(
    repo: Path, reviewers: list[str], scope: ReviewScope, guidance: str
) -> dict:
    """Execute one thread and retain its result or failure for the client."""
    label = ", ".join(LENSES[name] for name in reviewers)
    turn = None

    async def on_activity(message: str) -> None:
        logger.info("%s: %s", label, message)

    async def on_turn(value: object) -> None:
        nonlocal turn
        turn = value

    try:
        result = await run_review(
            CodexReviewer(on_activity=on_activity, on_turn=on_turn),
            repo_path=repo,
            lenses=reviewers,
            scope=scope,
            guidance=guidance,
        )
        return {"reviewers": reviewers, "status": "completed", "result": result.model_dump(mode="json"), "error": None}
    except asyncio.CancelledError:
        if turn is not None:
            try:
                await turn.interrupt()
            except Exception:
                logger.exception("Could not interrupt %s", label)
        raise
    except Exception as error:
        logger.exception("%s failed", label)
        return {"reviewers": reviewers, "status": "failed", "result": None, "error": str(error)}


async def perform_session(
    repo: Path, reviewers: list[str], scope: ReviewScope,
    guidance: str, mode: ExecutionMode,
) -> dict:
    groups = [reviewers] if mode == "together" else [[name] for name in reviewers]
    runs = await asyncio.gather(
        *(perform_run(repo, group, scope, guidance) for group in groups)
    )
    successful = [run["result"] for run in runs if run["result"] is not None]
    return {
        "mode": mode,
        "status": "completed" if len(successful) == len(runs) else (
            "partial" if successful else "failed"
        ),
        "runs": runs,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="Repository or directory to review")
    parser.add_argument("--mode", choices=("together", "separate"), default="together",
                        help="One shared thread or one thread per reviewer (default: together)")
    parser.add_argument("--reviewer", action="append", choices=tuple(LENSES),
                        help="Select a reviewer; repeat to select several (default: core reviewers)")
    parser.add_argument("--scope", choices=("repository", "current_changes"), default="repository")
    parser.add_argument("--guidance", default="", help="Additional context or priorities")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(levelname)s: %(message)s")
    repo = args.repo.expanduser().resolve()
    if not repo.is_dir():
        parser.error(f"repository path is not a directory: {repo}")
    reviewers = list(dict.fromkeys(args.reviewer or DEFAULT_LENSES))
    session = asyncio.run(perform_session(repo, reviewers, args.scope, args.guidance, args.mode))
    print(json.dumps(session, indent=2, ensure_ascii=False))
    return 0 if session["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

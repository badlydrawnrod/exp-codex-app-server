"""Run bundled repository reviewers and write only the validated JSON to stdout."""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from review_operation import (
    DEFAULT_REVIEWERS,
    REVIEWERS,
    ReviewerName,
    ReviewScope,
    run_review,
)

logger = logging.getLogger("review_json")


async def perform_review(
    repo_path: Path,
    reviewers: list[ReviewerName],
    scope: ReviewScope,
    guidance: str = "",
):
    async def on_activity(message: str) -> None:
        logger.info("%s", message)

    async def on_turn(_turn: object) -> None:
        logger.debug("Codex review turn started")

    async def on_trace(event: dict[str, object]) -> None:
        if event.get("kind") == "item":
            logger.info(
                "%s %s",
                event.get("type", "review item"),
                event.get("status", "updated"),
            )

    return await run_review(
        repo_path,
        reviewers,
        scope,
        on_activity,
        on_turn,
        on_trace,
        guidance,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Run bundled Codex reviewers. The validated review is written as JSON "
            "to stdout; progress and errors are logged to stderr."
        )
    )
    parser.add_argument("repo", type=Path, help="Repository or directory to review")
    parser.add_argument(
        "--reviewer",
        action="append",
        choices=tuple(REVIEWERS),
        dest="reviewers",
        help=(
            "Reviewer to run; repeat to select several (default: all core bundled "
            "reviewers; productionization-review and emerging-patterns-review are opt-in)"
        ),
    )
    parser.add_argument(
        "--guidance",
        default="",
        help="Additional context or priorities for the reviewers",
    )
    parser.add_argument(
        "--scope",
        choices=("repository", "current_changes"),
        default="repository",
        help="Review the whole repository or current changes (default: repository)",
    )
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        stream=sys.stderr,
        format="%(levelname)s: %(message)s",
    )

    repo_path = args.repo.expanduser().resolve()
    if not repo_path.is_dir():
        parser.error(f"repository path is not a directory: {repo_path}")

    reviewers: list[ReviewerName] = args.reviewers or list(DEFAULT_REVIEWERS)
    scope: ReviewScope = args.scope
    logger.info(
        "Reviewing %s with %s",
        repo_path,
        ", ".join(REVIEWERS[name] for name in reviewers),
    )
    try:
        review = asyncio.run(
            perform_review(repo_path, reviewers, scope, args.guidance)
        )
    except Exception:
        logger.exception("Review failed")
        return 1

    sys.stdout.write(review.model_dump_json(indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

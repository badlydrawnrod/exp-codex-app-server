"""Run bundled repository reviewers and write only the validated JSON to stdout."""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from codex_reviewer import DEFAULT_LENSES, LENSES, CodexReviewer
from exp_codex_app_server.review_operation import run_review

logger = logging.getLogger("review_json")


async def log_activity(message: str) -> None:
    logger.info("%s", message)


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
        choices=tuple(LENSES),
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

    lenses = args.reviewers or DEFAULT_LENSES
    logger.info(
        "Reviewing %s with %s",
        repo_path,
        ", ".join(LENSES[name] for name in lenses),
    )
    try:
        review = asyncio.run(
            run_review(
                CodexReviewer(on_activity=log_activity),
                repo_path=repo_path,
                lenses=lenses,
                scope=args.scope,
                guidance=args.guidance,
            )
        )
    except Exception:
        logger.exception("Review failed")
        return 1

    sys.stdout.write(review.model_dump_json(indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

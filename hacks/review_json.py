"""Run one review and write only the validated JSON result to stdout."""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from exp_codex_app_server.review_operation import Reviewer, run_review

logger = logging.getLogger("review_json")


async def log_activity(message: str) -> None:
    logger.info("%s", message)


def select_engine(name: str) -> tuple[Reviewer, dict[str, str], list[str]]:
    """Load only the chosen reviewer and its available and default lenses."""
    if name == "pyproject":
        from pyproject_reviewer import DEFAULT_LENSES, LENSES, review_pyproject

        return review_pyproject, LENSES, DEFAULT_LENSES

    from codex_reviewer import DEFAULT_LENSES, LENSES, CodexReviewer

    return CodexReviewer(), LENSES, DEFAULT_LENSES


def main() -> int:
    # Choose the reviewer first so --help and validation use its lens names.
    selection = argparse.ArgumentParser(add_help=False)
    selection.add_argument(
        "--engine",
        choices=("codex", "pyproject"),
        default="codex",
        help="Run bundled Codex skills (default) or check the root pyproject.toml offline",
    )
    options, _ = selection.parse_known_args()
    reviewer, available, defaults = select_engine(options.engine)

    parser = argparse.ArgumentParser(description=__doc__, parents=[selection])
    parser.add_argument("repo", type=Path, help="Repository or directory to review")
    parser.add_argument(
        "--reviewer",
        action="append",
        dest="reviewers",
        choices=tuple(available),
        help=f"Select a lens. Repeat for several. Defaults to {', '.join(defaults)}.",
    )
    parser.add_argument(
        "--guidance",
        default="",
        help="Additional context or priorities for Codex",
    )
    parser.add_argument(
        "--scope",
        choices=("repository", "current_changes"),
        default="repository",
        help="Review the repository (default) or current changes (Codex only)",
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

    lenses = args.reviewers or defaults
    logger.info(
        "Reviewing %s with %s",
        repo_path,
        ", ".join(available[name] for name in lenses),
    )
    try:
        review = asyncio.run(
            run_review(
                reviewer,
                repo_path=repo_path,
                lenses=lenses,
                scope=args.scope,
                guidance=args.guidance,
                on_activity=log_activity,
            )
        )
    except Exception as error:
        logger.error("Review failed: %s", error)
        return 1

    sys.stdout.write(review.model_dump_json(indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

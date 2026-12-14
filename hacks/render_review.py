"""Render one saved ReviewResult as a report without starting Codex."""

import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

from exp_codex_app_server.html_report import render_html
from exp_codex_app_server.markdown_report import render_markdown
from exp_codex_app_server.review_contract import ReviewResult


def main() -> int:
    renderers = {"markdown": render_markdown, "html": render_html}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", required=True, choices=renderers)
    parser.add_argument("review", type=Path, nargs="?", help="Review JSON (default stdin)")
    args = parser.parse_args()
    try:
        data = args.review.read_bytes() if args.review else sys.stdin.buffer.read()
        review = ReviewResult.model_validate_json(data)
    except OSError as error:
        parser.error(str(error))
    except ValidationError as error:
        issue = error.errors(include_input=False)[0]
        field = ".".join(map(str, issue["loc"])) or "JSON"
        parser.error(f"Expected one ReviewResult from review_json.py ({field}: {issue['msg']})")

    sys.stdout.buffer.write(renderers[args.format](review).encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

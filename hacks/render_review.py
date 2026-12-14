"""Render one saved review or session as a report without starting Codex."""

import argparse
import sys
from pathlib import Path
from typing import get_args

from pydantic import ValidationError

from exp_codex_app_server.html_report import render_html
from exp_codex_app_server.markdown_report import render_markdown
from exp_codex_app_server.review_contract import ReviewResult, Severity
from exp_codex_app_server.review_session import SessionResult


def main() -> int:
    renderers = {"markdown": render_markdown, "html": render_html}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", required=True, choices=renderers)
    parser.add_argument(
        "--session", action="store_true", help="Read session JSON from review_threads_json.py"
    )
    parser.add_argument(
        "--severity", choices=get_args(Severity), help="Show only findings of this severity"
    )
    parser.add_argument("review", type=Path, nargs="?", help="Review JSON (default stdin)")
    args = parser.parse_args()
    model = SessionResult if args.session else ReviewResult
    producer = "review_threads_json.py" if args.session else "review_json.py"
    try:
        data = args.review.read_bytes() if args.review else sys.stdin.buffer.read()
        review = model.model_validate_json(data)
    except OSError as error:
        parser.error(str(error))
    except ValidationError as error:
        issue = error.errors(include_input=False)[0]
        field = ".".join(map(str, issue["loc"])) or "JSON"
        parser.error(f"Expected one {model.__name__} from {producer} ({field}: {issue['msg']})")

    sys.stdout.buffer.write(renderers[args.format](review, severity=args.severity).encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

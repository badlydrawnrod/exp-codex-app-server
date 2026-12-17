"""Installed ``review`` command for running and rendering saved sessions."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path
from typing import Sequence

from .html_report import render_html
from .markdown_report import render_markdown
from .review_artifact import (
    ReviewArtifactError,
    capture_session_sources,
    dumps_session,
    loads_session,
)
from .review_contract import ReviewRequest, ReviewerRequest, RunnerOption, ScopeRequest, StrategyRequest
from .review_session import ReviewSession
from .scope_resolution import resolve_scope, resolve_target


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="review", description="Run and render repository reviews")
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", help="run reviewers against a repository")
    run.add_argument("target", help="repository to review; resolved from the current directory")
    run.add_argument("--reviewer", action="append", required=True, metavar="REVIEWER")
    run.add_argument("--runner")
    run.add_argument("--strategy", action="append", default=[], metavar="RUNNER:STRATEGY")
    run.add_argument("--option", action="append", default=[], metavar="[RUNNER:]NAME=VALUE")
    run.add_argument("--path", action="append", default=[])
    run.add_argument("--changes", action="store_true", help="include current working-tree changes")
    run.add_argument("--branch", action="store_true", help="review commits since the merge base with the default branch")
    run.add_argument("--base", help="override the branch base, or select the base for an explicit comparison")
    run.add_argument("--head", help="head ref for an explicit comparison with --base")
    run.add_argument("--pr", type=int)
    run.add_argument("--format", choices=("json", "markdown", "html"), default="json")
    run.add_argument("--severity", choices=("info", "low", "medium", "high"))

    render = commands.add_parser("render", help="render a saved JSON review session")
    render.add_argument("input", help="JSON artifact path, or - to read stdin")
    render.add_argument("--format", choices=("markdown", "html"), required=True)
    render.add_argument("--severity", choices=("info", "low", "medium", "high"))
    return parser


def _reviewer_selector(value: str) -> ReviewerRequest:
    if ":" not in value:
        return ReviewerRequest(reviewer=value)
    runner, reviewer = value.split(":", 1)
    if not runner or not reviewer or ":" in reviewer:
        raise ValueError(f"Invalid reviewer selector: {value!r}")
    return ReviewerRequest(reviewer=reviewer, runner=runner)


def _strategy(value: str) -> StrategyRequest:
    runner, separator, strategy = value.partition(":")
    if not separator or not runner or not strategy or ":" in strategy:
        raise ValueError(f"Invalid strategy assignment: {value!r}; expected RUNNER:STRATEGY")
    return StrategyRequest(runner=runner, strategy=strategy)


def _option(value: str) -> RunnerOption:
    left, separator, content = value.partition("=")
    if not separator or not left or "\x00" in value:
        raise ValueError(f"Invalid runner option: {value!r}; expected [RUNNER:]NAME=VALUE")
    if ":" in left:
        runner, name = left.split(":", 1)
        if not runner or not name or ":" in name:
            raise ValueError(f"Invalid runner option: {value!r}")
        return RunnerOption(runner=runner, name=name, value=content)
    return RunnerOption(name=left, value=content)


def _scope(args: argparse.Namespace) -> ScopeRequest:
    paths = tuple(args.path)
    if args.pr is not None:
        if args.branch or args.changes or args.base or args.head:
            raise ValueError("--pr cannot be combined with --branch, --changes, --base or --head")
        kind = "pull_request"
    elif args.branch:
        if args.head is not None:
            raise ValueError("--head cannot be combined with --branch")
        kind = "branch_changes" if args.changes else "branch"
    elif args.base is not None or args.head is not None:
        if args.branch or args.changes:
            raise ValueError("Explicit --base/--head cannot be combined with --branch or --changes")
        if not args.base or not args.head:
            raise ValueError("Explicit comparisons require both --base and --head")
        kind = "comparison"
    elif args.changes:
        kind = "changes"
    elif paths:
        kind = "paths"
    else:
        kind = "repository"
    return ScopeRequest(
        kind=kind,
        paths=paths,
        base_ref=args.base,
        head_ref=args.head,
        pull_request=args.pr,
    )


def _request(args: argparse.Namespace) -> ReviewRequest:
    return ReviewRequest(
        target=args.target,
        scope=_scope(args),
        reviewers=tuple(_reviewer_selector(value) for value in args.reviewer),
        runner=args.runner,
        strategies=tuple(_strategy(value) for value in args.strategy),
        options=tuple(_option(value) for value in args.option),
    )


def _catalogs():
    # Keep Codex and its SDK out of core and offline-render imports.
    from .preflight import preflight_review
    from .runners.definitions import (
        CODEX_DEFAULT_RUNNER,
        CODEX_OPTION_DEFINITIONS,
        CODEX_REVIEWER_DEFINITIONS,
        CODEX_RUNNER_DEFINITION,
    )

    return (
        preflight_review,
        CODEX_REVIEWER_DEFINITIONS,
        {CODEX_RUNNER_DEFINITION.id: CODEX_RUNNER_DEFINITION},
        CODEX_DEFAULT_RUNNER,
        CODEX_OPTION_DEFINITIONS,
    )


def _runner_implementations():
    from .runners.codex import CodexReviewer

    return {"codex": CodexReviewer()}


async def _run(args: argparse.Namespace) -> tuple[str, int]:
    from .providers.github import GitHubProvider
    from .orchestrate import orchestrate_session

    request = _request(args)
    target = resolve_target(request.target)
    request = request.model_copy(update={"target": str(target)})
    resolved = resolve_scope(target, request.scope, provider=GitHubProvider())
    preflight, reviewers, runners, default_runner, options = _catalogs()
    plan = preflight(
        request,
        resolved,
        reviewers=reviewers,
        runners=runners,
        default_runner=default_runner,
        options=options,
    )
    implementations = _runner_implementations() if any(group.reviewers for group in plan.groups) else {}

    async def activity(message: str) -> None:
        print(message, file=sys.stderr, flush=True)

    session = await orchestrate_session(
        request,
        resolved,
        plan,
        runners=implementations,
        on_activity=activity,
    )
    session = capture_session_sources(session, target=target)
    output = _render(session, args.format, args.severity)
    return output, 0 if session.status == "completed" else 1


def _render(session: ReviewSession, output_format: str, severity: str | None) -> str:
    if output_format == "json":
        if severity is not None:
            raise ValueError("--severity cannot be used with JSON output")
        return dumps_session(session)
    if output_format == "markdown":
        return render_markdown(session, severity=severity)
    return render_html(session, severity=severity)


def _render_command(args: argparse.Namespace) -> str:
    if args.input == "-":
        value = sys.stdin.buffer.read()
    else:
        value = Path(args.input).read_bytes()
    session = loads_session(value)
    return _render(session, args.format, args.severity)


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            if args.format == "json" and args.severity is not None:
                raise ValueError("--severity cannot be used with JSON output")
            output, status = asyncio.run(_run(args))
        else:
            output = _render_command(args)
            status = 0
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, ReviewArtifactError, RuntimeError) as exc:
        print(f"review: {exc}", file=sys.stderr)
        return 2
    sys.stdout.write(output)
    return status


if __name__ == "__main__":
    raise SystemExit(main())

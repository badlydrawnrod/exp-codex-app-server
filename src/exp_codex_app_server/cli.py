"""Installed ``review`` command for running and rendering saved sessions."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import textwrap
from collections.abc import Sequence
from pathlib import Path

from .html_report import render_html
from .markdown_report import render_markdown
from .preflight import UnknownReviewerError
from .progress_display import ProgressDisplay
from .review_artifact import (
    ReviewArtifactError,
    capture_session_sources,
    dumps_session,
    loads_session,
)
from .review_contract import (
    ReviewerDefinition,
    ReviewerRequest,
    ReviewRequest,
    RunnerOption,
    ScopeRequest,
    StrategyRequest,
)
from .review_session import ReviewSession
from .scope_resolution import resolve_scope, resolve_target


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="review",
        description="Run and render repository reviews",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Get started:\n"
            "  review reviewers\n"
            "  review run . --reviewer grug --format markdown\n"
            "\n"
            "Listing reviewers works offline. Running a review requires Codex credentials.\n"
            "Use '.' for the current checkout. Omit scope flags to review the\n"
            "whole checkout, or add --changes to review local changes."
        ),
    )
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser(
        "run",
        help="run reviewers against a repository",
        description="Review the whole target checkout unless a scope option is given.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  review run . --reviewer grug --changes --format markdown\n"
            "  review run /path/to/repository --reviewer grug > review.json\n"
            "  review render review.json --format html > review.html\n"
            "\n"
            "Find reviewer IDs with 'review reviewers'. List runners with\n"
            "'review runners'; inspect one with 'review runners show ID'\n"
            "(for example, 'review runners show codex')."
        ),
    )
    run.add_argument("target", help="repository to review; use '.' for the current checkout")
    run.add_argument(
        "--reviewer", action="append", required=True, metavar="[RUNNER:]ID",
        help="reviewer ID from 'review reviewers'; repeat to select multiple reviewers",
    )
    scope = run.add_argument_group("scope")
    scope.add_argument("--path", action="append", default=[], help="limit findings to a path relative to the target; repeat to include more paths")
    scope.add_argument("--changes", action="store_true", help="review staged, unstaged and relevant untracked changes; combine with --branch to also include branch commits")
    scope.add_argument("--branch", action="store_true", help="review commits since the merge base with the default branch")
    scope.add_argument("--base", help="override the base for --branch; otherwise requires --head")
    scope.add_argument("--head", help="head ref for an explicit comparison; requires --base")
    scope.add_argument("--pr", type=int, help="review a GitHub pull request by number (requires authenticated gh and a GitHub origin)")

    output = run.add_argument_group("output")
    output.add_argument(
        "--format", choices=("json", "markdown", "html"), default="json",
        help="stdout format (default: json, a session you can render later)",
    )
    severity_help = "show only findings of this exact severity"
    output.add_argument(
        "--severity", choices=("info", "low", "medium", "high"),
        help=f"{severity_help}; requires Markdown or HTML",
    )

    runner = run.add_argument_group("runner settings")
    runner.add_argument("--runner", help="run all selected reviewers with this runner (bundled default: codex)")
    runner.add_argument("--strategy", action="append", default=[], metavar="RUNNER:STRATEGY", help="choose how a runner groups its reviewers; repeat for different runners")
    runner.add_argument("--option", action="append", default=[], metavar="[RUNNER:]NAME=VALUE", help="set a runner-specific option; repeat to pass more options")

    render = commands.add_parser("render", help="render a saved JSON review session")
    render.add_argument("input", help="JSON artifact path, or - to read stdin")
    render.add_argument("--format", choices=("markdown", "html"), required=True, help="report format written to stdout")
    render.add_argument("--severity", choices=("info", "low", "medium", "high"), help=severity_help)

    reviewers = commands.add_parser(
        "reviewers",
        help="list registered reviewers",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Find reviewer IDs without a checkout or Codex credentials.\n"
            "\n"
            "Examples:\n"
            "  review reviewers\n"
            "  review reviewers --runner codex\n"
            "  review reviewers --format json"
        ),
    )
    reviewers.add_argument("--runner", metavar="ID", help="show reviewers compatible with this runner")
    reviewers.add_argument("--format", choices=("text", "json"), default="text", help="output format (default: text)")

    runners = commands.add_parser(
        "runners",
        help="list registered runners",
        epilog="Inspect a runner with: review runners show ID",
    )
    runners.add_argument("--format", choices=("text", "json"), default="text")
    runner_commands = runners.add_subparsers(dest="runner_command")
    runner_show = runner_commands.add_parser("show", help="show a runner's capabilities")
    runner_show.add_argument("id", metavar="ID")
    runner_show.add_argument("--format", choices=("text", "json"), default="text")
    runners.set_defaults(runner_command="list")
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


def _discovery_catalogs():
    # Discovery reads definitions only; it does not load runner implementations.
    from .runners.definitions import (
        CODEX_OPTION_DEFINITIONS,
        CODEX_REVIEWER_DEFINITIONS,
        CODEX_RUNNER_DEFINITION,
    )

    return (
        CODEX_REVIEWER_DEFINITIONS,
        {CODEX_RUNNER_DEFINITION.id: CODEX_RUNNER_DEFINITION},
        CODEX_OPTION_DEFINITIONS,
    )


def _reviewers_text(
    reviewers: Sequence[ReviewerDefinition], default_runner: str
) -> str:
    if not reviewers:
        return "No reviewers registered.\n"

    shared = reviewers[0].compatible_runners
    if any(reviewer.compatible_runners != shared for reviewer in reviewers):
        shared = frozenset()
    heading = "Available reviewers"
    if len(shared) == 1:
        heading += f" (all run with {next(iter(shared))})"
    elif shared:
        heading += f" (shared runners: {', '.join(sorted(shared))})"
    lines = [heading, ""]
    id_width = max(len(reviewer.id) for reviewer in reviewers)
    for reviewer in reviewers:
        prefix = f"  {reviewer.id:<{id_width}}  "
        detail = reviewer.summary or reviewer.description
        if not shared:
            detail += f" [runners: {', '.join(sorted(reviewer.compatible_runners))}]"
        if reviewer.required_runner:
            detail += f" [requires: {reviewer.required_runner}]"
        lines.extend(textwrap.wrap(
            detail,
            width=88,
            initial_indent=prefix,
            subsequent_indent=" " * len(prefix),
            break_long_words=False,
            break_on_hyphens=False,
        ))

    example = next((item for item in reviewers if item.id == "grug"), reviewers[0])
    selector = example.id
    if not example.required_runner and default_runner not in example.compatible_runners:
        selector = f"{min(example.compatible_runners)}:{selector}"
    lines.extend(["", f"Use a reviewer ID: review run . --reviewer {selector} --format markdown"])
    return "\n".join(lines) + "\n"


def _reviewers_command(args: argparse.Namespace) -> str:
    from .discovery import reviewer_records
    from .runners.definitions import CODEX_DEFAULT_RUNNER

    reviewers, runners, _options = _discovery_catalogs()
    if args.runner is not None and args.runner not in runners:
        raise ValueError(f"Unknown runner: {args.runner}")
    records = reviewer_records(reviewers, runners)
    if args.runner is not None:
        records = tuple(
            record for record in records if args.runner in record["compatible_runners"]
        )
    if args.format == "json":
        return json.dumps({"version": 1, "reviewers": records}, indent=2) + "\n"
    return _reviewers_text(
        tuple(reviewers[record["id"]] for record in records), CODEX_DEFAULT_RUNNER
    )


def _runner_text(record: dict[str, object]) -> str:
    def wrapped(label: str, value: str) -> list[str]:
        prefix = f"{label}: "
        return textwrap.wrap(
            prefix + value,
            width=88,
            subsequent_indent=" " * len(prefix),
            break_long_words=False,
            break_on_hyphens=False,
        ) or [prefix]

    lines = [
        f"Runner: {record['id']}",
    ]
    for label, value in (
        ("Description", str(record["description"])),
        ("Reviewers", ", ".join(record["reviewers"]) or "(none)"),
        ("Scope kinds", ", ".join(record["scope_kinds"]) or "(none)"),
        ("Input kinds", ", ".join(record["input_kinds"]) or "(none)"),
        ("Strategies", ", ".join(record["strategies"]) or "(none)"),
        ("Default strategy", record["default_strategy"] or "(none)"),
    ):
        lines.extend(wrapped(label, str(value)))
    lines.extend(
        [
            "",
            "Options",
            "-------",
            "Use --option [RUNNER:]NAME=VALUE. Unqualified options apply to every selected",
            "runner; qualified options apply only to the named runner.",
        ]
    )
    options = record["options"]
    if options:
        for option in options:
            constraints = str(option["value_description"])
            if option["choices"]:
                constraints = f"one of: {', '.join(option['choices'])}"
            default = option["default"] if option["default"] is not None else "(none)"
            lines.append(
                f"\n  {option['name']} ({option['value_type']}; {constraints}; "
                f"default: {default}; repeatable: {'yes' if option['repeatable'] else 'no'})"
            )
            lines.extend(textwrap.wrap(
                str(option["description"]),
                width=84,
                initial_indent="    ",
                subsequent_indent="    ",
                break_long_words=False,
                break_on_hyphens=False,
            ))
    else:
        lines.append("  (none)")
    return "\n".join(lines) + "\n"


def _runners_command(args: argparse.Namespace) -> str:
    from .discovery import runner_records

    reviewers, runners, options = _discovery_catalogs()
    records = runner_records(reviewers, runners, options)
    if args.runner_command == "show":
        record = next((item for item in records if item["id"] == args.id), None)
        if record is None:
            raise ValueError(f"Unknown runner: {args.id}")
        if args.format == "json":
            return json.dumps({"version": 1, "runner": record}, indent=2) + "\n"
        return _runner_text(record)
    if args.format == "json":
        listing = [{"id": record["id"], "description": record["description"]} for record in records]
        return json.dumps({"version": 1, "runners": listing}, indent=2) + "\n"
    if not records:
        return "No runners registered.\n"
    lines = ["Runners:"]
    lines.extend(f"{record['id']} — {record['description']}" for record in records)
    return "\n".join(lines) + "\n"


async def _run(args: argparse.Namespace) -> tuple[str, int]:
    from .orchestrate import orchestrate_session
    from .providers.github import GitHubProvider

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
    progress = ProgressDisplay(sys.stderr, total_runs=_planned_run_count(plan))
    heartbeat = asyncio.create_task(progress.heartbeat())
    final_status = "failed"
    try:
        session = await orchestrate_session(
            request,
            resolved,
            plan,
            runners=implementations,
            on_progress=progress.on_progress,
        )
        final_status = session.status
    except asyncio.CancelledError:
        final_status = "interrupted"
        raise
    finally:
        heartbeat.cancel()
        try:
            await heartbeat
        except asyncio.CancelledError:
            pass
        progress.finish(final_status)
    session = capture_session_sources(session, target=target)
    output = _render(session, args.format, args.severity)
    return output, 0 if session.status == "completed" else 1


def _planned_run_count(plan) -> int:
    applicable = {item.reviewer for item in plan.reviewers if item.applicable}
    total = 0
    for group in plan.groups:
        count = sum(reviewer in applicable for reviewer in group.reviewers)
        if group.strategy == "joint":
            total += int(count > 0)
        else:
            total += count
    return total


def _render(session: ReviewSession, output_format: str, severity: str | None) -> str:
    if output_format == "json":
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
                raise ValueError(
                    "--severity cannot be used with JSON output. "
                    "Use --format markdown or --format html."
                )
            output, status = asyncio.run(_run(args))
        elif args.command == "render":
            output = _render_command(args)
            status = 0
        elif args.command == "reviewers":
            output = _reviewers_command(args)
            status = 0
        else:
            output = _runners_command(args)
            status = 0
    except KeyboardInterrupt:
        return 130
    except UnknownReviewerError as exc:
        print(f"review: {exc}. See 'review reviewers' for valid IDs.", file=sys.stderr)
        return 2
    except (OSError, ValueError, ReviewArtifactError, RuntimeError) as exc:
        print(f"review: {exc}", file=sys.stderr)
        return 2
    sys.stdout.write(output)
    return status


if __name__ == "__main__":
    raise SystemExit(main())

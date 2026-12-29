"""Resolve and validate reviewer requests before any runner is started."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from pydantic import BaseModel, Field

from .review_contract import (
    InputKind,
    ResolvedScope,
    ReviewerDefinition,
    ReviewRequest,
    RunnerDefinition,
    RunnerOption,
    ScopeKind,
    Strategy,
)


class PreflightError(ValueError):
    """The request cannot be executed as selected."""


class UnknownReviewerError(PreflightError):
    """The requested reviewer is not registered."""


@dataclass(frozen=True)
class RunnerOptionDefinition:
    """One supported runner option, its validation, and discovery metadata."""

    name: str
    description: str
    validate_value: Callable[[str], str | None]
    value_type: str = "string"
    value_description: str = "Any string value."
    choices: tuple[str, ...] = ()
    default: str | None = None
    repeatable: bool = False


class ResolvedReviewer(BaseModel, frozen=True, extra="forbid"):
    request_index: int = Field(ge=0)
    reviewer: str = Field(min_length=1)
    runner: str = Field(min_length=1)
    applicable: bool
    reason: str | None = None


class RunnerGroup(BaseModel, frozen=True, extra="forbid"):
    runner: str = Field(min_length=1)
    reviewers: tuple[str, ...]
    strategy: Strategy
    options: tuple[RunnerOption, ...] = ()
    supports_shared_context: bool = False


class PreflightPlan(BaseModel, frozen=True, extra="forbid"):
    """Validated execution choices in request order."""

    reviewers: tuple[ResolvedReviewer, ...]
    groups: tuple[RunnerGroup, ...]


ApplicabilityCheck = Callable[[ReviewerDefinition, ResolvedScope], str | None]


def _scope_input(scope_kind: ScopeKind) -> InputKind:
    if scope_kind in {"repository", "branch", "comparison", "pull_request"}:
        return "diff" if scope_kind != "repository" else "repository"
    if scope_kind == "paths":
        return "paths"
    return "diff"


def _always_applicable(_reviewer: ReviewerDefinition, _scope: ResolvedScope) -> str | None:
    return None


def _valid_string(_value: str) -> str | None:
    return None


def preflight_review(
    request: ReviewRequest,
    resolved_scope: ResolvedScope,
    *,
    reviewers: Mapping[str, ReviewerDefinition],
    runners: Mapping[str, RunnerDefinition],
    default_runner: str | None = None,
    options: Mapping[str, Mapping[str, RunnerOptionDefinition]] | None = None,
    applicability: ApplicabilityCheck = _always_applicable,
) -> PreflightPlan:
    """Validate every request choice, then return applicable ordered groups.

    Applicability is evaluated only after selector, capability, strategy and
    option validation, so no invalid request can reach a runner.
    """
    if resolved_scope.request != request.scope:
        raise PreflightError("Resolved scope does not match the requested scope")
    if len({item.reviewer for item in request.reviewers}) != len(request.reviewers):
        raise PreflightError("A reviewer may be selected only once")

    input_kind = _scope_input(request.scope.kind)
    resolved: list[tuple[int, ReviewerDefinition, str]] = []
    selected_runners: list[str] = []
    for index, selector in enumerate(request.reviewers):
        definition = reviewers.get(selector.reviewer)
        if definition is None:
            raise UnknownReviewerError(f"Unknown reviewer: {selector.reviewer}")
        if definition.id != selector.reviewer:
            raise PreflightError(f"Reviewer catalog key disagrees with definition: {selector.reviewer}")
        qualified = selector.runner
        if request.runner is not None and qualified is not None and qualified != request.runner:
            raise PreflightError(
                f"Reviewer {selector.reviewer} selects runner {qualified}, "
                f"which conflicts with --runner {request.runner}"
            )
        runner_id = request.runner or qualified or definition.required_runner or default_runner
        if runner_id is None:
            raise PreflightError(
                f"No runner is selected or configured for reviewer {selector.reviewer}"
            )
        runner = runners.get(runner_id)
        if runner is None:
            raise PreflightError(f"Unknown runner: {runner_id}")
        if runner.id != runner_id:
            raise PreflightError(f"Runner catalog key disagrees with definition: {runner_id}")
        if runner_id not in definition.compatible_runners or definition.required_runner not in (None, runner_id):
            raise PreflightError(
                f"Runner {runner_id} is not compatible with reviewer {selector.reviewer}"
            )
        if definition.id not in runner.reviewers:
            raise PreflightError(
                f"Runner {runner_id} does not support reviewer {selector.reviewer}"
            )
        scope_kind = request.scope.kind
        if scope_kind not in definition.scope_kinds or input_kind not in definition.input_kinds:
            raise PreflightError(
                f"Reviewer {selector.reviewer} does not support scope {scope_kind}"
            )
        if scope_kind not in runner.scope_kinds or input_kind not in runner.input_kinds:
            raise PreflightError(f"Runner {runner_id} does not support scope {scope_kind}")
        resolved.append((index, definition, runner_id))
        if runner_id not in selected_runners:
            selected_runners.append(runner_id)

    strategy_by_runner: dict[str, Strategy] = {}
    for assignment in request.strategies:
        if assignment.runner in strategy_by_runner:
            raise PreflightError(f"Duplicate strategy assignment for runner {assignment.runner}")
        if assignment.runner not in selected_runners:
            raise PreflightError(
                f"Strategy assignment names unselected runner {assignment.runner}"
            )
        runner = runners[assignment.runner]
        if assignment.strategy not in runner.strategies:
            raise PreflightError(
                f"Runner {assignment.runner} does not support strategy {assignment.strategy}"
            )
        strategy_by_runner[assignment.runner] = assignment.strategy

    for runner_id in selected_runners:
        runner = runners[runner_id]
        strategy = strategy_by_runner.get(runner_id, runner.default_strategy)
        if strategy is None:
            raise PreflightError(f"Runner {runner_id} has no configured default strategy")
        if strategy not in runner.strategies:
            raise PreflightError(
                f"Runner {runner_id} does not support strategy {strategy}"
            )
        strategy_by_runner[runner_id] = strategy

    option_definitions = options or {}
    routed_options: dict[str, list[RunnerOption]] = {
        runner_id: [] for runner_id in selected_runners
    }
    option_counts: dict[tuple[str, str], int] = {}
    for option in request.options:
        option_runners = selected_runners if option.runner is None else [option.runner]
        if option.runner is not None and option.runner not in routed_options:
            raise PreflightError(f"Option names unselected runner {option.runner}")
        for runner_id in option_runners:
            definition = option_definitions.get(runner_id, {}).get(option.name)
            if definition is None:
                raise PreflightError(
                    f"Runner {runner_id} does not support option {option.name}"
                )
            if definition.name != option.name:
                raise PreflightError(
                    f"Option catalog key disagrees with definition: {runner_id}:{option.name}"
                )
            error = definition.validate_value(option.value)
            if error:
                raise PreflightError(
                    f"Invalid value for option {runner_id}:{option.name}: {error}"
                )
            key = (runner_id, option.name)
            option_counts[key] = option_counts.get(key, 0) + 1
            if option_counts[key] > 1 and not definition.repeatable:
                raise PreflightError(
                    f"Runner option {runner_id}:{option.name} may be supplied only once"
                )
            routed_options[runner_id].append(
                RunnerOption(runner=runner_id, name=option.name, value=option.value)
            )

    resolved_reviewers: list[ResolvedReviewer] = []
    reviewers_by_runner: dict[str, list[str]] = {runner: [] for runner in selected_runners}
    for index, definition, runner_id in resolved:
        reason = applicability(definition, resolved_scope)
        item = ResolvedReviewer(
            request_index=index,
            reviewer=definition.id,
            runner=runner_id,
            applicable=reason is None,
            reason=reason,
        )
        resolved_reviewers.append(item)
        if item.applicable:
            reviewers_by_runner[runner_id].append(definition.id)

    groups = tuple(
        RunnerGroup(
            runner=runner_id,
            reviewers=tuple(reviewers_by_runner[runner_id]),
            strategy=strategy_by_runner[runner_id],
            options=tuple(routed_options[runner_id]),
            supports_shared_context=runners[runner_id].supports_shared_context,
        )
        for runner_id in selected_runners
    )
    return PreflightPlan(reviewers=tuple(resolved_reviewers), groups=groups)


def unrestricted_reviewer(
    reviewer_id: str,
    compatible_runners: frozenset[str],
    *,
    description: str | None = None,
    required_runner: str | None = None,
    summary: str | None = None,
) -> ReviewerDefinition:
    """Convenience declaration for a reviewer supporting every CLI scope."""
    return ReviewerDefinition(
        id=reviewer_id,
        description=description or f"Review using {reviewer_id}.",
        scope_kinds=frozenset(
            {"repository", "paths", "changes", "branch", "branch_changes", "comparison", "pull_request"}
        ),
        input_kinds=frozenset({"repository", "paths", "diff"}),
        compatible_runners=compatible_runners,
        required_runner=required_runner,
        summary=summary,
    )


def unrestricted_runner(
    runner_id: str,
    reviewer_ids: frozenset[str],
    *,
    description: str | None = None,
    strategies: frozenset[Strategy] = frozenset({"independent", "sequential", "joint"}),
    default_strategy: Strategy | None = "independent",
    supports_shared_context: bool = False,
) -> RunnerDefinition:
    """Convenience declaration for a runner supporting every CLI scope."""
    return RunnerDefinition(
        id=runner_id,
        description=description or f"Execute reviews with {runner_id}.",
        reviewers=reviewer_ids,
        scope_kinds=frozenset(
            {"repository", "paths", "changes", "branch", "branch_changes", "comparison", "pull_request"}
        ),
        input_kinds=frozenset({"repository", "paths", "diff"}),
        strategies=strategies,
        default_strategy=default_strategy,
        supports_shared_context=supports_shared_context,
    )


def non_empty_option(
    name: str,
    description: str | None = None,
    *,
    default: str | None = None,
) -> RunnerOptionDefinition:
    """Declare an option whose value must contain at least one non-space character."""
    return RunnerOptionDefinition(
        name=name,
        description=description or f"Set the {name} option.",
        validate_value=lambda value: None if value.strip() else "must not be empty",
        value_description="A non-empty string.",
        default=default,
    )


def string_option(
    name: str,
    description: str | None = None,
    *,
    value_description: str = "Any string value.",
    default: str | None = None,
    repeatable: bool = False,
) -> RunnerOptionDefinition:
    """Declare an option accepting any string, including values containing '='."""
    return RunnerOptionDefinition(
        name=name,
        description=description or f"Set the {name} option.",
        validate_value=_valid_string,
        value_description=value_description,
        default=default,
        repeatable=repeatable,
    )


def choice_option(
    name: str,
    choices: tuple[str, ...],
    description: str | None = None,
    *,
    default: str | None = None,
) -> RunnerOptionDefinition:
    """Declare a string option restricted to a discoverable set of choices."""
    allowed = frozenset(choices)
    return RunnerOptionDefinition(
        name=name,
        description=description or f"Set the {name} option.",
        validate_value=lambda value: None if value in allowed else (
            f"must be one of: {', '.join(sorted(allowed))}"
        ),
        value_description="One of the listed choices.",
        choices=tuple(sorted(allowed)),
        default=default,
    )

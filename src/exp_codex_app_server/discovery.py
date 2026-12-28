"""Stable discovery records derived from the registered execution catalogs."""

from collections.abc import Mapping

from .preflight import RunnerOptionDefinition
from .review_contract import ReviewerDefinition, RunnerDefinition


def _validate_catalogs(
    reviewers: Mapping[str, ReviewerDefinition],
    runners: Mapping[str, RunnerDefinition],
) -> None:
    for reviewer_id, reviewer in reviewers.items():
        if reviewer.id != reviewer_id:
            raise ValueError(f"Reviewer catalog key disagrees with definition: {reviewer_id}")
        if not reviewer.description.strip():
            raise ValueError(f"Reviewer has no description: {reviewer_id}")
        for runner_id in reviewer.compatible_runners:
            runner = runners.get(runner_id)
            if runner is None or reviewer_id not in runner.reviewers:
                raise ValueError(
                    f"Reviewer {reviewer_id} and runner {runner_id} disagree on compatibility"
                )

    for runner_id, runner in runners.items():
        if runner.id != runner_id:
            raise ValueError(f"Runner catalog key disagrees with definition: {runner_id}")
        if not runner.description.strip():
            raise ValueError(f"Runner has no description: {runner_id}")
        for reviewer_id in runner.reviewers:
            reviewer = reviewers.get(reviewer_id)
            if reviewer is None or runner_id not in reviewer.compatible_runners:
                raise ValueError(
                    f"Runner {runner_id} and reviewer {reviewer_id} disagree on compatibility"
                )


def reviewer_records(
    reviewers: Mapping[str, ReviewerDefinition],
    runners: Mapping[str, RunnerDefinition],
) -> tuple[dict[str, object], ...]:
    """Return reviewer capabilities in stable, JSON-ready ID order."""
    _validate_catalogs(reviewers, runners)
    return tuple(
        {
            "id": reviewer.id,
            "description": reviewer.description,
            "compatible_runners": sorted(reviewer.compatible_runners),
            "required_runner": reviewer.required_runner,
            "scope_kinds": sorted(reviewer.scope_kinds),
            "input_kinds": sorted(reviewer.input_kinds),
        }
        for reviewer in sorted(reviewers.values(), key=lambda item: item.id)
    )


def runner_records(
    reviewers: Mapping[str, ReviewerDefinition],
    runners: Mapping[str, RunnerDefinition],
    options: Mapping[str, Mapping[str, RunnerOptionDefinition]] | None = None,
) -> tuple[dict[str, object], ...]:
    """Return runner capabilities and option descriptions in stable order."""
    _validate_catalogs(reviewers, runners)
    option_catalog = options or {}
    records = []
    for runner in sorted(runners.values(), key=lambda item: item.id):
        runner_options = option_catalog.get(runner.id, {})
        for option_name, option in runner_options.items():
            if option.name != option_name:
                raise ValueError(
                    f"Option catalog key disagrees with definition: {runner.id}:{option_name}"
                )
            if not option.description.strip():
                raise ValueError(f"Runner option has no description: {runner.id}:{option_name}")
        records.append(
            {
                "id": runner.id,
                "description": runner.description,
                "reviewers": sorted(runner.reviewers),
                "scope_kinds": sorted(runner.scope_kinds),
                "input_kinds": sorted(runner.input_kinds),
                "strategies": sorted(runner.strategies),
                "default_strategy": runner.default_strategy,
                "options": [
                    {
                        "name": option.name,
                        "description": option.description,
                        "value_type": option.value_type,
                        "value_description": option.value_description,
                        "choices": sorted(option.choices),
                        "default": option.default,
                        "repeatable": option.repeatable,
                    }
                    for option in sorted(runner_options.values(), key=lambda item: item.name)
                ],
            }
        )
    return tuple(records)

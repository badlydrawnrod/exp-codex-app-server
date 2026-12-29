"""Discovery records stay aligned with registered execution capabilities."""

import pytest

from exp_codex_app_server.discovery import reviewer_records, runner_records
from exp_codex_app_server.preflight import (
    string_option,
    unrestricted_reviewer,
    unrestricted_runner,
)
from exp_codex_app_server.runners.definitions import (
    CODEX_OPTION_DEFINITIONS,
    CODEX_REVIEWER_DEFINITIONS,
    CODEX_RUNNER_DEFINITION,
)


def test_registered_codex_records_have_descriptions_and_stable_capabilities() -> None:
    reviewers = CODEX_REVIEWER_DEFINITIONS
    runners = {CODEX_RUNNER_DEFINITION.id: CODEX_RUNNER_DEFINITION}

    reviewer_data = reviewer_records(reviewers, runners)
    runner_data = runner_records(reviewers, runners, CODEX_OPTION_DEFINITIONS)

    assert [item["id"] for item in reviewer_data] == sorted(reviewers)
    assert all(item["description"] for item in reviewer_data)
    assert reviewer_data[0]["compatible_runners"] == ["codex"]
    assert reviewer_data[0]["scope_kinds"] == sorted(reviewers[reviewer_data[0]["id"]].scope_kinds)
    assert [item["id"] for item in runner_data] == ["codex"]
    assert runner_data[0]["reviewers"] == sorted(reviewers)
    options = {item["name"]: item for item in runner_data[0]["options"]}
    assert options["guidance"] == {
        "name": "guidance",
        "description": "Additional instructions supplied to the Codex runner.",
        "value_type": "string",
        "value_description": "Any string value.",
        "choices": [],
        "default": None,
        "repeatable": True,
    }
    assert options["model"]["default"] == "gpt-6-luna"
    assert options["model"]["choices"] == []
    assert options["effort"]["default"] == "high"
    assert options["effort"]["choices"] == ["high", "low", "medium", "minimal", "xhigh"]


def test_discovery_records_reject_one_sided_reviewer_compatibility() -> None:
    reviewers = {"grug": unrestricted_reviewer("grug", frozenset({"codex"}))}
    runners = {"codex": unrestricted_runner("codex", frozenset())}

    with pytest.raises(ValueError, match="disagree on compatibility"):
        reviewer_records(reviewers, runners)


def test_discovery_records_reject_one_sided_runner_compatibility() -> None:
    reviewers = {"grug": unrestricted_reviewer("grug", frozenset({"other"}))}
    runners = {"codex": unrestricted_runner("codex", frozenset({"grug"}))}

    with pytest.raises(ValueError, match="disagree on compatibility"):
        runner_records(reviewers, runners)


def test_discovery_records_reject_catalog_key_mismatches() -> None:
    reviewers = {"other": unrestricted_reviewer("grug", frozenset({"codex"}))}
    runners = {"codex": unrestricted_runner("codex", frozenset({"grug"}))}

    with pytest.raises(ValueError, match="Reviewer catalog key disagrees"):
        reviewer_records(reviewers, runners)


def test_discovery_records_sort_runner_options_by_name() -> None:
    reviewers = {"grug": unrestricted_reviewer("grug", frozenset({"codex"}))}
    runners = {"codex": unrestricted_runner("codex", frozenset({"grug"}))}
    options = {
        "codex": {
            "zeta": string_option("zeta", "Zed option."),
            "alpha": string_option("alpha", "Alpha option."),
        }
    }

    record = runner_records(reviewers, runners, options)[0]

    assert [item["name"] for item in record["options"]] == ["alpha", "zeta"]
    assert record["options"][0]["value_type"] == "string"
    assert record["options"][0]["choices"] == []
    assert record["options"][0]["default"] is None
    assert record["options"][0]["repeatable"] is False


def test_discovery_records_sort_runner_ids() -> None:
    reviewers = {
        "grug": unrestricted_reviewer("grug", frozenset({"zeta", "alpha"}))
    }
    runners = {
        "zeta": unrestricted_runner("zeta", frozenset({"grug"})),
        "alpha": unrestricted_runner("alpha", frozenset({"grug"})),
    }

    assert [item["id"] for item in runner_records(reviewers, runners)] == ["alpha", "zeta"]

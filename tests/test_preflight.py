"""Preflight rejects invalid requests before orchestration and preserves order."""

import pytest

from exp_codex_app_server.preflight import (
    PreflightError,
    choice_option,
    non_empty_option,
    preflight_review,
    string_option,
    unrestricted_reviewer,
    unrestricted_runner,
)
from exp_codex_app_server.review_contract import (
    ResolvedScope,
    ReviewerRequest,
    ReviewRequest,
    RunnerOption,
    ScopeRequest,
    StrategyRequest,
)
from exp_codex_app_server.runners.catalog import CODEX_REVIEWER_SKILLS
from exp_codex_app_server.runners.definitions import (
    CODEX_OPTION_DEFINITIONS,
    CODEX_REVIEWER_DEFINITIONS,
    CODEX_RUNNER_DEFINITION,
)


def resolved(scope: ScopeRequest | None = None) -> ResolvedScope:
    selected = scope or ScopeRequest(kind="repository")
    return ResolvedScope(request=selected, head={"side": "head", "kind": "working_tree"})


def codex_request(*reviewers: ReviewerRequest, **changes) -> ReviewRequest:
    return ReviewRequest(
        target="/work/repo",
        reviewers=reviewers or (ReviewerRequest(reviewer="grug"),),
        **changes,
    )


def definitions():
    return CODEX_REVIEWER_DEFINITIONS, {"codex": CODEX_RUNNER_DEFINITION}


def test_resolves_default_runner_strategy_and_request_order() -> None:
    reviewers, runners = definitions()
    plan = preflight_review(
        codex_request(
            ReviewerRequest(reviewer="skeptic"),
            ReviewerRequest(reviewer="grug"),
        ),
        resolved(),
        reviewers=reviewers,
        runners=runners,
        default_runner="codex",
    )

    assert [(item.reviewer, item.runner, item.request_index) for item in plan.reviewers] == [
        ("skeptic", "codex", 0),
        ("grug", "codex", 1),
    ]
    assert plan.groups[0].reviewers == ("skeptic", "grug")
    assert plan.groups[0].strategy == "independent"


def test_cli_reviewer_ids_map_to_packaged_codex_skill_names() -> None:
    assert set(CODEX_REVIEWER_DEFINITIONS) == set(CODEX_REVIEWER_SKILLS)
    assert CODEX_REVIEWER_SKILLS["grug"] == "grug-review"


def test_qualified_reviewer_selects_runner_and_required_runner_is_honored() -> None:
    reviewer_defs = {
        "only": unrestricted_reviewer("only", frozenset({"special"}), required_runner="special")
    }
    runner_defs = {"special": unrestricted_runner("special", frozenset({"only"}))}
    request = codex_request(ReviewerRequest(reviewer="only"))
    plan = preflight_review(
        request,
        resolved(),
        reviewers=reviewer_defs,
        runners=runner_defs,
    )
    assert plan.reviewers[0].runner == "special"


@pytest.mark.parametrize(
    ("review_request", "reviewers", "runners", "default_runner", "message"),
    [
        (codex_request(ReviewerRequest(reviewer="missing")), *definitions(), "codex", "Unknown reviewer"),
        (codex_request(ReviewerRequest(reviewer="grug", runner="other"), runner="codex"), *definitions(), "codex", "conflicts with --runner"),
        (codex_request(ReviewerRequest(reviewer="grug")), *definitions(), "missing", "Unknown runner"),
        (codex_request(ReviewerRequest(reviewer="grug")), *definitions(), None, "No runner is selected"),
    ],
)
def test_rejects_unknown_and_mismatched_reviewers_before_execution(
    review_request, reviewers, runners, default_runner, message
) -> None:
    with pytest.raises(PreflightError, match=message):
        preflight_review(
            review_request,
            resolved(),
            reviewers=reviewers,
            runners=runners,
            default_runner=default_runner,
        )


def test_rejects_incompatible_runner_and_unsupported_scope() -> None:
    reviewer_defs = {"grug": unrestricted_reviewer("grug", frozenset({"codex"}))}
    runner_defs = {"codex": unrestricted_runner("codex", frozenset())}
    with pytest.raises(PreflightError, match="does not support reviewer"):
        preflight_review(
            codex_request(), resolved(), reviewers=reviewer_defs, runners=runner_defs,
            default_runner="codex",
        )

    narrow = reviewer_defs["grug"].model_copy(update={"scope_kinds": frozenset({"repository"})})
    with pytest.raises(PreflightError, match="does not support scope changes"):
        preflight_review(
            codex_request(scope=ScopeRequest(kind="changes")),
            resolved(ScopeRequest(kind="changes")),
            reviewers={"grug": narrow},
            runners={"codex": unrestricted_runner("codex", frozenset({"grug"}))},
            default_runner="codex",
        )

    unsupported_runner = unrestricted_runner("codex", frozenset({"grug"})).model_copy(
        update={"scope_kinds": frozenset({"repository"})}
    )
    with pytest.raises(PreflightError, match="Runner codex does not support scope changes"):
        preflight_review(
            codex_request(scope=ScopeRequest(kind="changes")),
            resolved(ScopeRequest(kind="changes")),
            reviewers=reviewer_defs,
            runners={"codex": unsupported_runner},
            default_runner="codex",
        )


def test_strategy_override_and_invalid_assignments() -> None:
    reviewers, runners = definitions()
    request = codex_request(
        ReviewerRequest(reviewer="grug"),
        strategies=(StrategyRequest(runner="codex", strategy="joint"),),
    )
    assert preflight_review(
        request, resolved(), reviewers=reviewers, runners=runners, default_runner="codex"
    ).groups[0].strategy == "joint"

    for strategies, message in (
        ((StrategyRequest(runner="codex", strategy="joint"),) * 2, "Duplicate strategy"),
        ((StrategyRequest(runner="unused", strategy="joint"),), "unselected runner"),
        ((StrategyRequest(runner="codex", strategy="joint"),), "does not support strategy"),
    ):
        runner_defs = runners
        if message == "does not support strategy":
            runner_defs = {"codex": unrestricted_runner("codex", frozenset({"grug"}), strategies=frozenset({"independent"}))}
        with pytest.raises(PreflightError, match=message):
            preflight_review(
                codex_request(ReviewerRequest(reviewer="grug"), strategies=strategies),
                resolved(), reviewers=reviewers, runners=runner_defs, default_runner="codex",
            )


def test_strategy_requires_a_default_when_no_override_exists() -> None:
    reviewers, _ = definitions()
    runner = unrestricted_runner("codex", frozenset({"grug"}), default_strategy=None)
    with pytest.raises(PreflightError, match="no configured default strategy"):
        preflight_review(
            codex_request(), resolved(), reviewers=reviewers, runners={"codex": runner},
            default_runner="codex",
        )


def test_routes_qualified_and_unqualified_options_and_keeps_equals_in_value() -> None:
    reviewer_defs = {
        "grug": unrestricted_reviewer("grug", frozenset({"codex", "other"})),
        "skeptic": unrestricted_reviewer("skeptic", frozenset({"other"})),
    }
    runner_defs = {
        "codex": unrestricted_runner("codex", frozenset({"grug"})),
        "other": unrestricted_runner("other", frozenset({"grug", "skeptic"})),
    }
    opts = {"codex": {"guidance": string_option("guidance")}, "other": {"guidance": string_option("guidance")}}
    request = codex_request(
        ReviewerRequest(reviewer="grug", runner="codex"),
        ReviewerRequest(reviewer="skeptic", runner="other"),
        options=(RunnerOption(name="guidance", value="a=b=c"),),
    )
    plan = preflight_review(request, resolved(), reviewers=reviewer_defs, runners=runner_defs, options=opts)
    assert [group.options[0].value for group in plan.groups] == ["a=b=c", "a=b=c"]


@pytest.mark.parametrize(
    ("option", "message"),
    [
        (RunnerOption(runner="unused", name="guidance", value="x"), "unselected runner"),
        (RunnerOption(runner="codex", name="unknown", value="x"), "does not support option"),
    ],
)
def test_rejects_invalid_runner_options(option, message) -> None:
    reviewers, runners = definitions()
    with pytest.raises(PreflightError, match=message):
        preflight_review(
            codex_request(options=(option,)), resolved(), reviewers=reviewers, runners=runners,
            default_runner="codex", options=CODEX_OPTION_DEFINITIONS,
        )


def test_rejects_invalid_runner_option_value_before_execution() -> None:
    reviewers, runners = definitions()
    with pytest.raises(PreflightError, match="must not be empty"):
        preflight_review(
            codex_request(options=(RunnerOption(runner="codex", name="required", value=" "),)),
            resolved(),
            reviewers=reviewers,
            runners=runners,
            default_runner="codex",
            options={"codex": {"required": non_empty_option("required")}},
        )


def test_rejects_unknown_choice_and_duplicate_non_repeatable_option() -> None:
    reviewers, runners = definitions()
    options = {"codex": {"effort": choice_option("effort", ("low", "high"))}}
    with pytest.raises(PreflightError, match="must be one of: high, low"):
        preflight_review(
            codex_request(options=(RunnerOption(name="effort", value="maximum"),)),
            resolved(), reviewers=reviewers, runners=runners, default_runner="codex", options=options,
        )
    with pytest.raises(PreflightError, match="may be supplied only once"):
        preflight_review(
            codex_request(options=(
                RunnerOption(name="effort", value="low"),
                RunnerOption(name="effort", value="high"),
            )),
            resolved(), reviewers=reviewers, runners=runners, default_runner="codex", options=options,
        )


def test_unqualified_option_must_be_supported_by_every_selected_runner() -> None:
    reviewer_defs = {
        "grug": unrestricted_reviewer("grug", frozenset({"codex", "other"})),
        "skeptic": unrestricted_reviewer("skeptic", frozenset({"other"})),
    }
    runner_defs = {
        "codex": unrestricted_runner("codex", frozenset({"grug"})),
        "other": unrestricted_runner("other", frozenset({"grug", "skeptic"})),
    }
    request = codex_request(
        ReviewerRequest(reviewer="grug", runner="codex"),
        ReviewerRequest(reviewer="skeptic", runner="other"),
        options=(RunnerOption(name="guidance", value="check this"),),
    )
    with pytest.raises(PreflightError, match="Runner other does not support option guidance"):
        preflight_review(
            request,
            resolved(),
            reviewers=reviewer_defs,
            runners=runner_defs,
            options={"codex": {"guidance": string_option("guidance")}},
        )


def test_supported_reviewer_without_matching_input_is_not_applicable() -> None:
    reviewers, runners = definitions()
    selected_scope = resolved(ScopeRequest(kind="changes"))
    plan = preflight_review(
        codex_request(ReviewerRequest(reviewer="grug"), ReviewerRequest(reviewer="skeptic"), scope=selected_scope.request),
        selected_scope,
        reviewers=reviewers,
        runners=runners,
        default_runner="codex",
        applicability=lambda reviewer, _scope: "No matching TOML changes" if reviewer.id == "skeptic" else None,
    )

    assert [(item.reviewer, item.applicable, item.reason) for item in plan.reviewers] == [
        ("grug", True, None),
        ("skeptic", False, "No matching TOML changes"),
    ]
    assert plan.groups[0].reviewers == ("grug",)


def test_all_not_applicable_group_is_retained_without_executable_members() -> None:
    reviewers, runners = definitions()
    selected_scope = resolved(ScopeRequest(kind="changes"))
    plan = preflight_review(
        codex_request(scope=selected_scope.request), selected_scope, reviewers=reviewers,
        runners=runners, default_runner="codex", applicability=lambda *_: "Empty diff",
    )
    assert plan.reviewers[0].applicable is False
    assert plan.groups[0].reviewers == ()

"""Production capability declarations for the bundled Codex runner."""

from ..preflight import (
    choice_option,
    non_empty_option,
    string_option,
    unrestricted_reviewer,
    unrestricted_runner,
)
from ..review_contract import ReviewerDefinition, RunnerDefinition
from .catalog import (
    CODEX_REVIEWER_ENTRIES,
    CODEX_REVIEWER_SKILLS,
    packaged_reviewer_description,
)

CODEX_RUNNER_ID = "codex"
CODEX_DEFAULT_RUNNER = CODEX_RUNNER_ID
CODEX_DEFAULT_MODEL = "gpt-6-luna"
CODEX_DEFAULT_EFFORT = "high"
CODEX_EFFORT_CHOICES = ("minimal", "low", "medium", "high", "xhigh")

CODEX_REVIEWER_DEFINITIONS: dict[str, ReviewerDefinition] = {
    reviewer_id: unrestricted_reviewer(
        reviewer_id,
        frozenset({CODEX_RUNNER_ID}),
        description=packaged_reviewer_description(skill_name),
        summary=CODEX_REVIEWER_ENTRIES[skill_name][1],
    )
    for reviewer_id, skill_name in CODEX_REVIEWER_SKILLS.items()
}

CODEX_RUNNER_DEFINITION: RunnerDefinition = unrestricted_runner(
    CODEX_RUNNER_ID,
    frozenset(CODEX_REVIEWER_DEFINITIONS),
    description="Run bundled reviewers with the OpenAI Codex app server.",
)

CODEX_OPTION_DEFINITIONS = {
    CODEX_RUNNER_ID: {
        "guidance": string_option(
            "guidance",
            "Additional instructions supplied to the Codex runner.",
            repeatable=True,
        ),
        "model": non_empty_option(
            "model",
            "Codex model identifier to use for the review.",
            default=CODEX_DEFAULT_MODEL,
        ),
        "effort": choice_option(
            "effort",
            CODEX_EFFORT_CHOICES,
            "Reasoning effort for the Codex review; accepted levels depend on the model.",
            default=CODEX_DEFAULT_EFFORT,
        ),
    }
}

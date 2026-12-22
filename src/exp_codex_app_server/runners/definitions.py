"""Production capability declarations for the bundled Codex runner."""

from ..preflight import string_option, unrestricted_reviewer, unrestricted_runner
from ..review_contract import ReviewerDefinition, RunnerDefinition
from .catalog import CODEX_REVIEWER_SKILLS, packaged_reviewer_description

CODEX_RUNNER_ID = "codex"
CODEX_DEFAULT_RUNNER = CODEX_RUNNER_ID

CODEX_REVIEWER_DEFINITIONS: dict[str, ReviewerDefinition] = {
    reviewer_id: unrestricted_reviewer(
        reviewer_id,
        frozenset({CODEX_RUNNER_ID}),
        description=packaged_reviewer_description(skill_name),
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
            "guidance", "Additional instructions supplied to the Codex runner."
        ),
    }
}

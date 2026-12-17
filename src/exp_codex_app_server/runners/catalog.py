"""Reviewer definitions bundled with the Codex runner."""

CODEX_REVIEWERS: dict[str, str] = {
    "grug-review": "Grug",
    "skeptic-review": "Skeptic",
    "aiken-drum-review": "Aiken Drum",
    "nasreddin-review": "Nasreddin",
    "sisyphus-review": "Sisyphus",
    "productionization-review": "Productionization",
    "emerging-patterns-review": "Emerging Patterns",
}

DEFAULT_CODEX_REVIEWERS: list[str] = [
    "grug-review",
    "skeptic-review",
    "aiken-drum-review",
    "nasreddin-review",
    "sisyphus-review",
]

# CLI reviewer IDs are concise; skill resource names remain package-owned IDs.
CODEX_REVIEWER_SKILLS: dict[str, str] = {
    reviewer.removesuffix("-review"): reviewer for reviewer in CODEX_REVIEWERS
}

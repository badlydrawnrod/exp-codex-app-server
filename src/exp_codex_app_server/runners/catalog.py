"""Reviewer definitions bundled with the Codex runner."""

from importlib.resources import files

# Skill name → display name and short discovery summary.
CODEX_REVIEWER_ENTRIES: dict[str, tuple[str, str]] = {
    "grug-review": ("Grug", "Spot overengineering and maintenance risks"),
    "skeptic-review": ("Skeptic", "Flag weak assumptions and plausible failure cases"),
    "aiken-drum-review": ("Aiken Drum", "Find stale files, unused dependencies, and other cruft"),
    "nasreddin-review": ("Nasreddin", "Challenge the premise of a proposal"),
    "sisyphus-review": ("Sisyphus", "Find duplication worth consolidating"),
    "productionization-review": ("Productionization", "Find experiments worth turning into supported tools"),
    "emerging-patterns-review": ("Emerging Patterns", "Find shared ideas across experiments"),
}

CODEX_REVIEWERS = {skill: name for skill, (name, _) in CODEX_REVIEWER_ENTRIES.items()}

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


def packaged_reviewer_description(skill_name: str) -> str:
    """Read a reviewer's concise description from its packaged skill metadata."""
    path = files(__package__).joinpath("reviewer_skills", skill_name, "SKILL.md")
    content = path.read_text(encoding="utf-8")
    lines = content.splitlines()
    if not lines or lines[0].strip() != "---":
        raise RuntimeError(f"Bundled reviewer metadata has no front matter: {skill_name}")
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, separator, value = line.partition(":")
        if separator and key.strip() == "description":
            description = value.strip()
            if description:
                return description
            break
    raise RuntimeError(f"Bundled reviewer metadata has no description: {skill_name}")

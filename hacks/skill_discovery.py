from pathlib import Path

from openai_codex import AsyncCodex, SkillInput
from openai_codex.generated.v2_all import (
    SkillsExtraRootsSetResponse,
    SkillsListResponse,
)


async def discover_bundled_skills(
    codex: AsyncCodex, repo_path: Path, skills_dir: Path, names: list[str]
) -> list[SkillInput]:
    """Register the shared root and select the exact enabled skills discovered there."""
    # The high-level SDK does not yet expose these app-server methods.
    await codex._client.request(
        "skills/extraRoots/set",
        {"extraRoots": [str(skills_dir)]},
        response_model=SkillsExtraRootsSetResponse,
    )
    result = await codex._client.request(
        "skills/list",
        {"cwds": [str(repo_path)], "forceReload": True},
        response_model=SkillsListResponse,
    )
    if len(result.data) != 1 or Path(result.data[0].cwd).resolve() != repo_path:
        raise RuntimeError(f"Unexpected skills/list response for {repo_path}")

    entry = result.data[0]
    skills = []
    for name in names:
        expected_path = (skills_dir / name / "SKILL.md").resolve()
        match = next(
            (
                skill
                for skill in entry.skills
                if skill.name == name
                and Path(skill.path.root).resolve() == expected_path
            ),
            None,
        )
        if match is None or not match.enabled:
            errors = "; ".join(
                f"{error.path}: {error.message}" for error in entry.errors
            )
            detail = f" Discovery errors: {errors}" if errors else ""
            reason = "disabled" if match else "not discovered"
            raise RuntimeError(
                f"Bundled skill {name} is {reason}: {expected_path}.{detail}"
            )
        skills.append(SkillInput(name=name, path=match.path.root))
    return skills

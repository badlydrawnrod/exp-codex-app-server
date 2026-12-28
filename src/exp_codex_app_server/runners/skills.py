from collections.abc import Iterator
from contextlib import contextmanager
from importlib.resources import as_file, files
from pathlib import Path

from openai_codex import SkillInput

from .catalog import CODEX_REVIEWERS


@contextmanager
def packaged_skill_directory() -> Iterator[Path]:
    """Expose the installed package's reviewer skills as filesystem paths."""
    resource = files("exp_codex_app_server.runners").joinpath("reviewer_skills")
    with as_file(resource) as directory:
        yield Path(directory)


def packaged_skill_inputs(skills_dir: Path, names: list[str]) -> list[SkillInput]:
    """Build explicit skill inputs from package resources, independent of the target."""
    skills: list[SkillInput] = []
    for name in names:
        if name not in CODEX_REVIEWERS:
            raise ValueError(f"Unknown bundled Codex reviewer: {name}")
        path = (skills_dir / name / "SKILL.md").resolve()
        if not path.is_file():
            raise RuntimeError(f"Bundled skill is missing: {path}")
        skills.append(SkillInput(name=name, path=str(path)))
    return skills

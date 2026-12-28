"""Installed-package ownership of Codex reviewer definitions and skills."""

from importlib.resources import files
from pathlib import Path

import pytest

from exp_codex_app_server.runners.catalog import CODEX_REVIEWERS as LENSES
from exp_codex_app_server.runners.catalog import (
    DEFAULT_CODEX_REVIEWERS as DEFAULT_LENSES,
)
from exp_codex_app_server.runners.skills import (
    packaged_skill_directory,
    packaged_skill_inputs,
)


@pytest.mark.parametrize("target_has_shadow", [False, True])
def test_bundled_skill_wins_when_target_skill_is_missing_or_shadows_it(
    tmp_path: Path, target_has_shadow: bool
) -> None:
    target = tmp_path / "target"
    target.mkdir()
    target_skill_path = target / ".agents" / "skills" / "grug-review" / "SKILL.md"
    if target_has_shadow:
        target_skill_path.parent.mkdir(parents=True)
        target_skill_path.write_text("target copy", encoding="utf-8")

    with packaged_skill_directory() as skill_dir:
        bundled_path = skill_dir / "grug-review" / "SKILL.md"
        selected = packaged_skill_inputs(skill_dir, ["grug-review"])

        assert len(selected) == 1
        assert selected[0].name == "grug-review"
        assert Path(selected[0].path).resolve() == bundled_path.resolve()
        if target_has_shadow:
            assert Path(selected[0].path).read_text(encoding="utf-8") != "target copy"


def test_reviewer_registry_and_skill_files_are_package_owned() -> None:
    assert "grug-review" in LENSES
    assert set(DEFAULT_LENSES) <= LENSES.keys()
    names = {
        "aiken-drum-review",
        "emerging-patterns-review",
        "grug-review",
        "nasreddin-review",
        "productionization-review",
        "sisyphus-review",
        "skeptic-review",
    }
    assert set(LENSES) == names

    for name in names:
        skill = files("exp_codex_app_server.runners").joinpath(
            "reviewer_skills", name, "SKILL.md"
        )
        assert skill.is_file(), f"Missing packaged resource: {name}/SKILL.md"
        assert skill.read_text(encoding="utf-8").strip()

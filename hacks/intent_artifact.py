"""Provisional, offline-readable wrapper for a saved review session.

This experiment keeps the existing ``SessionResult`` unchanged and stores the
request and reviewer identity beside it. The format is intentionally local to
``hacks/`` until the surrounding experiments settle the saved-session contract.
"""

import argparse
import json
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from exp_codex_app_server.review_session import SessionResult


class IntentRequest(BaseModel):
    """The caller-supplied intent needed to interpret a review session."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    target: str
    scope: Literal["repository", "current_changes"]
    guidance: str
    lenses: list[str] = Field(min_length=1)


class IntentArtifact(BaseModel):
    """Saved intent and the validated run outcomes from one review session."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format: Literal["codex-review-intent/experimental-1"] = (
        "codex-review-intent/experimental-1"
    )
    request: IntentRequest
    reviewer: str
    session: SessionResult

    @model_validator(mode="after")
    def check_identity_and_lenses(self) -> Self:
        if not self.request.target.strip():
            raise ValueError("Expected a non-empty review target")
        if not self.reviewer.strip():
            raise ValueError("Expected a non-empty reviewer identity")
        lenses = self.request.lenses
        if any(not lens.strip() for lens in lenses) or len(set(lenses)) != len(lenses):
            raise ValueError("Expected distinct, non-empty requested lens names")
        run_lenses = [lens for run in self.session.runs for lens in run.reviewers]
        if run_lenses != lenses:
            raise ValueError("Session run lenses must match requested lenses in order")
        return self


def save_artifact(path: Path, artifact: IntentArtifact) -> None:
    """Write one self-contained JSON artifact."""
    path.write_text(artifact.model_dump_json(indent=2) + "\n", encoding="utf-8")


def load_artifact(path: Path) -> IntentArtifact:
    """Validate a saved artifact without resolving its target or importing a reviewer."""
    return IntentArtifact.model_validate_json(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path, help="saved intent artifact to inspect")
    args = parser.parse_args()
    artifact = load_artifact(args.artifact)
    print(json.dumps(artifact.model_dump(mode="json"), indent=2))


if __name__ == "__main__":
    main()

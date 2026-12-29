"""Provisional combined artifact for review intent, outcomes, and source captures.

The generated ``session_id`` identifies this particular saved review, including
when another review happens to produce byte-for-byte identical outcomes. Source
access always uses a caller-supplied trusted path.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from intent_artifact import IntentArtifact, IntentRequest
from pydantic import BaseModel, ConfigDict, Field, model_validator
from source_artifact import SourceArtifact
from source_artifact import capture_source as _capture_source
from source_artifact import resolve_source as _resolve_source

from exp_codex_app_server.review_contract import SourceLocation
from exp_codex_app_server.review_session import SessionResult
from exp_codex_app_server.review_source import Resolution


class ReviewArtifact(BaseModel):
    """One review session, its request, and any explicitly captured sources."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format: Literal["codex-review-artifact/experimental-1"] = "codex-review-artifact/experimental-1"
    session_id: UUID = Field(default_factory=uuid4)
    intent: IntentArtifact
    sources: SourceArtifact = Field(default_factory=SourceArtifact)
    source_session_id: UUID | None = None

    @model_validator(mode="after")
    def check_source_identity(self) -> ReviewArtifact:
        if self.sources.captures and self.source_session_id != self.session_id:
            raise ValueError("source captures must be bound to this review session identity")
        if not self.sources.captures and self.source_session_id not in (None, self.session_id):
            raise ValueError("source binding does not match this review session identity")
        return self

    @classmethod
    def from_session(
        cls,
        *,
        session: SessionResult,
        request: IntentRequest,
        reviewer: str,
    ) -> ReviewArtifact:
        """Create an identified wrapper around one completed or partial run."""
        return cls(intent=IntentArtifact(request=request, reviewer=reviewer, session=session))

    def to_json(self) -> str:
        return self.model_dump_json(indent=2)

    @classmethod
    def from_json(cls, data: str | bytes) -> ReviewArtifact:
        return cls.model_validate_json(data)


def save_artifact(path: Path, artifact: ReviewArtifact) -> None:
    path.write_text(artifact.to_json() + "\n", encoding="utf-8")


def load_artifact(path: Path) -> ReviewArtifact:
    return ReviewArtifact.from_json(path.read_bytes())


def capture_source(
    artifact: ReviewArtifact,
    *,
    run_index: int,
    location: SourceLocation,
    trusted_path: Path,
    kind: Literal["pinned", "transient"],
    keep_excerpt: bool = False,
) -> ReviewArtifact:
    """Capture one cited source from the explicit caller-trusted path."""
    if artifact.sources.captures and artifact.source_session_id != artifact.session_id:
        raise ValueError("source captures are bound to a different review session")
    sources = _capture_source(
        artifact.intent.session,
        artifact.sources,
        run_index=run_index,
        location=location,
        trusted_path=trusted_path,
        kind=kind,
        keep_excerpt=keep_excerpt,
    )
    return artifact.model_copy(update={
        "sources": sources,
        "source_session_id": artifact.session_id,
    })


def resolve_source(
    artifact: ReviewArtifact,
    *,
    run_index: int | None,
    location: SourceLocation,
    trusted_path: Path | None,
) -> Resolution:
    """Resolve a source only when its saved session identity and run match."""
    from exp_codex_app_server.review_source import unverified

    if artifact.source_session_id != artifact.session_id:
        return unverified(location)
    return _resolve_source(
        artifact.intent.session,
        artifact.sources,
        run_index=run_index,
        location=location,
        trusted_path=trusted_path,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path, help="saved combined review artifact to inspect")
    args = parser.parse_args()
    artifact = load_artifact(args.artifact)
    print(json.dumps(artifact.model_dump(mode="json"), indent=2))


__all__ = [
    "ReviewArtifact", "capture_source", "load_artifact", "resolve_source", "save_artifact",
]


if __name__ == "__main__":
    main()

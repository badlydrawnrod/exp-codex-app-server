"""Experimental JSON source captures bound explicitly to one session run.

Paths to read are always supplied by the caller. Artifact JSON contains evidence
about a capture, but never directs this module to open a path.
"""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from exp_codex_app_server.review_contract import SourceLocation
from exp_codex_app_server.review_session import SessionResult
from exp_codex_app_server.review_source import (
    Resolution,
    Resolver,
    _excerpt,
    unverified,
)


class SourceCapture(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    run_index: int = Field(ge=1)
    location: SourceLocation
    digest: str
    kind: Literal["pinned", "transient"]
    saved_excerpt: str | None = None


class SourceArtifact(BaseModel):
    """JSON-serializable collection of captures, indexed by 1-based session run."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    version: Literal[1] = 1
    session_digest: str | None = None
    captures: tuple[SourceCapture, ...] = ()

    def to_json(self) -> str:
        return self.model_dump_json(indent=2)

    @classmethod
    def from_json(cls, data: str | bytes) -> SourceArtifact:
        return cls.model_validate_json(data)


def _review_location(session: SessionResult, run_index: int, location: SourceLocation) -> bool:
    if not 1 <= run_index <= len(session.runs):
        return False
    run = session.runs[run_index - 1]
    return run.status == "completed" and any(
        cited == location for finding in run.result.findings for cited in finding.locations
    )


def _session_digest(session: SessionResult) -> str:
    canonical = json.dumps(session.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return sha256(canonical.encode("utf-8")).hexdigest()


def capture_source(
    session: SessionResult,
    artifact: SourceArtifact,
    *,
    run_index: int,
    location: SourceLocation,
    trusted_path: Path,
    kind: Literal["pinned", "transient"],
    keep_excerpt: bool = False,
) -> SourceArtifact:
    """Capture a caller-selected file for a location present in a specific run.

    ``trusted_path`` is the only path read. In particular, artifact JSON and the
    review's reported ``location.path`` are never used as filesystem paths.
    """
    if not _review_location(session, run_index, location):
        raise ValueError("location is not cited by the selected completed run")
    session_digest = _session_digest(session)
    if artifact.session_digest is None and artifact.captures:
        raise ValueError("unbound artifact cannot contain captures")
    if artifact.session_digest not in (None, session_digest):
        raise ValueError("artifact is already associated with a different session")
    content = trusted_path.read_bytes()
    capture = SourceCapture(
        run_index=run_index,
        location=location.model_copy(deep=True),
        digest=sha256(content).hexdigest(),
        kind=kind,
        saved_excerpt=_excerpt(location, content) if keep_excerpt else None,
    )
    return artifact.model_copy(update={
        "session_digest": session_digest,
        "captures": (*artifact.captures, capture),
    })


def resolve_source(
    session: SessionResult,
    artifact: SourceArtifact,
    *,
    run_index: int | None,
    location: SourceLocation,
    trusted_path: Path | None,
) -> Resolution:
    """Resolve only a unique capture explicitly associated with the selected run.

    The caller supplies the file to check. A matching digest reports that the
    supplied bytes match the saved capture; it cannot establish what the reviewer
    actually read.
    """
    if (
        run_index is None
        or artifact.session_digest != _session_digest(session)
        or not _review_location(session, run_index, location)
    ):
        return unverified(location)
    matches = [
        item for item in artifact.captures
        if item.run_index == run_index and item.location == location
    ]
    if len(matches) != 1:
        return unverified(location)
    capture = matches[0]
    if trusted_path is None:
        return Resolution("unavailable", capture.kind, capture.saved_excerpt)
    try:
        content = trusted_path.read_bytes()
    except OSError:
        return Resolution("unavailable", capture.kind, capture.saved_excerpt)
    if sha256(content).hexdigest() != capture.digest:
        status = "stale" if capture.kind == "transient" else "unavailable"
        return Resolution(status, capture.kind, capture.saved_excerpt)
    return Resolution("resolved", capture.kind, _excerpt(location, content))


def source_resolver_for_run(
    session: SessionResult,
    artifact: SourceArtifact,
    *,
    run_index: int,
    trusted_paths: list[tuple[SourceLocation, Path]],
) -> Resolver:
    """Build a renderer resolver for one run using caller-supplied trusted paths."""
    def resolve(location: SourceLocation) -> Resolution:
        matching_paths = [path for known_location, path in trusted_paths if known_location == location]
        trusted_path = matching_paths[0] if len(matching_paths) == 1 else None
        return resolve_source(
            session,
            artifact,
            run_index=run_index,
            location=location,
            trusted_path=trusted_path,
        )

    return resolve


__all__ = [
    "SourceArtifact", "SourceCapture", "capture_source", "resolve_source",
    "source_resolver_for_run",
]

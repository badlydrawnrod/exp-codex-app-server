"""Run-scoped source capture and versioned review-session interchange."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from collections.abc import Iterator, Mapping
from contextlib import ExitStack, contextmanager
from hashlib import sha256
from pathlib import Path

from pydantic import ValidationError

from .review_contract import ResolvedSource, SourceContext, SourceLocation
from .review_session import ReviewSession


class ReviewArtifactError(ValueError):
    """A saved review artifact is malformed or uses an unsupported major version."""


def dumps_session(session: ReviewSession) -> str:
    """Serialize the full session as deterministic, presentation-free JSON."""
    return json.dumps(
        session.model_dump(mode="json"),
        ensure_ascii=False,
        indent=2,
    ) + "\n"


def loads_session(value: str | bytes) -> ReviewSession:
    """Validate a saved session and reject unknown artifact major versions."""
    try:
        raw = json.loads(value)
    except (json.JSONDecodeError, UnicodeDecodeError, TypeError) as exc:
        raise ReviewArtifactError(f"Invalid review JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise ReviewArtifactError("Review JSON must contain an object")
    if raw.get("format") != "exp-codex-review-session":
        raise ReviewArtifactError("Unrecognized review artifact format")
    version = raw.get("schema_version")
    if type(version) is not int or version != 1:
        raise ReviewArtifactError(f"Unsupported review schema version: {version!r}")
    try:
        return ReviewSession.model_validate(raw)
    except ValidationError as exc:
        raise ReviewArtifactError(f"Invalid review session: {exc}") from exc


def _safe_relative_path(value: str) -> tuple[str, ...] | None:
    if (
        not value
        or "\\" in value
        or "\x00" in value
        or value.startswith("/")
        or re.match(r"^[A-Za-z]:", value)
    ):
        return None
    parts = value.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        return None
    return tuple(parts)


def _source_identity(source: ResolvedSource | None) -> dict[str, object]:
    if source is None:
        return {"identity_known": False}
    identity_known = bool(source.revision or source.identity)
    return {
        "source_kind": source.kind,
        "reference": source.reference,
        "revision": source.revision,
        "provider": source.provider,
        "identity": source.identity,
        "identity_known": identity_known,
    }


def _unavailable(source: ResolvedSource | None) -> SourceContext:
    return SourceContext(status="unavailable", **_source_identity(source))


def _excerpt(content: bytes, location: SourceLocation, context_lines: int) -> tuple[int, int, str] | None:
    if location.start_line is None or location.start_line < 1:
        return None
    end = location.end_line if location.end_line is not None else location.start_line
    if end < location.start_line:
        return None
    try:
        lines = content.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        return None
    if end > len(lines):
        return None
    first = max(1, location.start_line - context_lines)
    last = min(len(lines), end + context_lines)
    text = "\n".join(lines[first - 1 : last])
    # Keep pathological generated lines from making an artifact unbounded.
    if len(text.encode("utf-8")) > 20_000:
        return None
    return first, last, text


def _capture_one(
    target: Path,
    roots: Mapping[str, Path | None],
    sources: Mapping[str, ResolvedSource | None],
    location: SourceLocation,
    *,
    context_lines: int,
) -> SourceContext:
    side = location.side
    source = sources.get(side)
    identity = _source_identity(source)
    root = roots.get(side)
    parts = _safe_relative_path(location.path)
    if root is None or parts is None:
        return SourceContext(status="unavailable", **identity)
    try:
        canonical_root = root.resolve(strict=True)
        candidate = canonical_root.joinpath(*parts)
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(canonical_root)
        if not resolved.is_file():
            return SourceContext(status="unavailable", **identity)
        content = resolved.read_bytes()
    except (OSError, RuntimeError, ValueError):
        return SourceContext(status="unavailable", **identity)
    excerpt = _excerpt(content, location, context_lines)
    if excerpt is None:
        return SourceContext(status="unavailable", **identity)
    first, last, text = excerpt
    return SourceContext(
        status="captured",
        first_line=first,
        last_line=last,
        excerpt=text,
        digest=sha256(content).hexdigest(),
        matches_reviewed_bytes="unknown",
        **identity,
    )


@contextmanager
def _revision_root(target: Path, revision: str) -> Iterator[Path]:
    """Yield a detached checkout for a resolved source revision."""
    if not re.fullmatch(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", revision):
        raise ValueError("Source revisions must be full Git object IDs")
    temp_dir = tempfile.TemporaryDirectory(prefix="review-cli-source-")
    worktree = Path(temp_dir.name) / "checkout"
    try:
        subprocess.run(
            ["git", "-C", str(target), "worktree", "add", "--detach", "--quiet", str(worktree), revision],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        yield worktree
    finally:
        subprocess.run(
            ["git", "-C", str(target), "worktree", "remove", "--force", str(worktree)],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        subprocess.run(
            ["git", "-C", str(target), "worktree", "prune"],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        temp_dir.cleanup()


def capture_session_sources(
    session: ReviewSession,
    *,
    target: Path | None = None,
    context_lines: int = 3,
) -> ReviewSession:
    """Attach bounded source context to findings using only each location's side.

    Captures are copied into the returned session. No renderer needs to open a
    source path, and working-tree content is never used for a committed side.
    """
    if context_lines < 0:
        raise ValueError("context_lines must be non-negative")
    root = (target or Path(session.request.target)).resolve()
    source_by_side = {
        "base": session.resolved_scope.base,
        "head": session.resolved_scope.head,
    }
    roots: dict[str, Path | None] = {"base": None, "head": None}
    with ExitStack() as stack:
        for side, source in source_by_side.items():
            if source is None:
                continue
            if source.kind == "working_tree":
                roots[side] = root
            elif source.revision:
                try:
                    roots[side] = stack.enter_context(_revision_root(root, source.revision))
                except (OSError, ValueError, subprocess.CalledProcessError, RuntimeError):
                    roots[side] = None
        runs = []
        for run in session.runs:
            if run.result is None:
                runs.append(run)
                continue
            findings = []
            for finding in run.result.findings:
                locations = [
                    location.model_copy(update={
                        "context": _capture_one(
                            root,
                            roots,
                            source_by_side,
                            location,
                            context_lines=context_lines,
                        )
                    })
                    for location in finding.locations
                ]
                findings.append(finding.model_copy(update={"locations": locations}))
            result = run.result.model_copy(update={"findings": findings})
            runs.append(run.model_copy(update={"result": result}))
    return session.model_copy(update={"runs": tuple(runs)})

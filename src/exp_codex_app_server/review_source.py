"""Experiment with trusted source files supplied separately from review JSON."""

from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Literal

from .review_contract import SourceLocation

SourceKind = Literal["pinned", "transient"]


@dataclass(frozen=True)
class Resolution:
    status: Literal["resolved", "stale", "unavailable", "unverified"]
    kind: SourceKind | None = None
    excerpt: str | None = None

    @property
    def label(self) -> str:
        if self.kind is None:
            return "Unverified · no unique source identity"
        label = f"{self.kind.capitalize()} · {self.status}"
        if self.status == "resolved" and self.excerpt is None:
            return label + " · no excerpt"
        if self.status != "resolved" and self.excerpt is not None:
            return label + " · saved excerpt"
        return label


Resolver = Callable[[SourceLocation], Resolution]


def unverified(location: SourceLocation) -> Resolution:
    return Resolution("unverified")


def location_label(location: SourceLocation) -> str:
    start, end = location.start_line, location.end_line
    lines = ""
    if start is not None:
        lines = f":{start}"
    if end is not None and end != start:
        lines += f"–{end}" if start is not None else f":?–{end}"
    return f"{location.path}{lines} ({location.side})"


def _excerpt(location: SourceLocation, content: bytes) -> str | None:
    start = location.start_line
    end = location.end_line if location.end_line is not None else start
    if start is None or end is None or not 1 <= start <= end:
        return None
    lines = content.splitlines()
    if end > len(lines):
        return None
    try:
        return b"\n".join(lines[start - 1 : end]).decode("utf-8")
    except UnicodeDecodeError:
        return None


@dataclass(frozen=True)
class ReviewedSource:
    """One review-time observation. Only the caller selects the file to read."""

    location: SourceLocation
    path: Path
    kind: SourceKind
    digest: bytes
    saved_excerpt: str | None

    @classmethod
    def capture(
        cls,
        location: SourceLocation,
        path: Path,
        *,
        kind: SourceKind,
        keep_excerpt: bool = False,
    ) -> "ReviewedSource":
        """Use an independent snapshot for pinned source and a working file otherwise."""
        content = path.read_bytes()
        return cls(
            location.model_copy(),
            path,
            kind,
            sha256(content).digest(),
            _excerpt(location, content) if keep_excerpt else None,
        )

    def resolve(self) -> Resolution:
        try:
            content = self.path.read_bytes()
        except OSError:
            return Resolution("unavailable", self.kind, self.saved_excerpt)
        if sha256(content).digest() != self.digest:
            # A replaced snapshot cannot stand in for the pinned bytes.
            status = "stale" if self.kind == "transient" else "unavailable"
            return Resolution(status, self.kind, self.saved_excerpt)
        return Resolution("resolved", self.kind, _excerpt(self.location, content))


def source_resolver(*sources: ReviewedSource) -> Resolver:
    """Bind captures for a single review. Coordinates alone cannot disambiguate runs."""
    def resolve(location: SourceLocation) -> Resolution:
        matches = [source for source in sources if source.location == location]
        if len(matches) != 1:
            return unverified(location)
        return matches[0].resolve()

    return resolve

"""Resolve caller-selected repositories and Git review scopes."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Protocol

from .review_contract import ResolvedScope, ResolvedSource, ReviewRequest, ScopeRequest


class ScopeResolutionError(ValueError):
    """A target or requested review scope cannot be resolved safely."""


class PullRequestProvider(Protocol):
    provider_id: str

    def default_branch(self, target: Path) -> str: ...

    def repository_identity(self, target: Path) -> str: ...

    def pull_request(self, target: Path, number: int) -> "PullRequest": ...


@dataclass(frozen=True)
class PullRequest:
    repository: str
    number: int
    base_oid: str
    head_oid: str


def _git(target: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    try:
        result = subprocess.run(
            ("git", "-C", str(target), *args),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except (OSError, RuntimeError) as exc:
        raise ScopeResolutionError("Git is required to resolve review scopes") from exc
    if check and result.returncode:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise ScopeResolutionError(detail or f"git {' '.join(args)} failed")
    return result


def resolve_target(target: str | Path, *, cwd: Path | None = None) -> Path:
    """Resolve a repository argument from the caller's working directory."""
    requested = Path(target).expanduser()
    if not requested.is_absolute():
        requested = (cwd or Path.cwd()) / requested
    try:
        directory = requested.resolve(strict=True)
    except OSError as exc:
        raise ScopeResolutionError(f"Target does not exist: {target}") from exc
    if not directory.is_dir():
        raise ScopeResolutionError(f"Target is not a directory: {directory}")
    result = _git(directory, "rev-parse", "--show-toplevel")
    root = Path(result.stdout.decode().strip()).resolve()
    return root


def resolve_request_target(
    request: ReviewRequest, *, cwd: Path | None = None
) -> ReviewRequest:
    """Return the request with its target normalized to the selected checkout."""
    target = resolve_target(request.target, cwd=cwd)
    return request.model_copy(update={"target": str(target)})


def validate_scope_paths(target: Path, paths: tuple[str, ...]) -> tuple[str, ...]:
    """Validate target-relative POSIX paths and reject symlink escapes."""
    root = target.resolve(strict=True)
    accepted: list[str] = []
    for value in paths:
        if (
            not value
            or "\\" in value
            or "\x00" in value
            or value.startswith("/")
            or value.startswith("//")
            or re.match(r"^[A-Za-z]:", value)
        ):
            raise ScopeResolutionError(f"Unsafe --path value: {value!r}")
        components = value.split("/")
        if any(part in {"", ".", ".."} for part in components):
            raise ScopeResolutionError(f"Unsafe --path value: {value!r}")
        candidate = root.joinpath(*components)
        try:
            resolved = candidate.resolve(strict=False)
            resolved.relative_to(root)
        except (OSError, RuntimeError, ValueError) as exc:
            raise ScopeResolutionError(
                f"Path resolves outside the target repository: {value!r}"
            ) from exc
        accepted.append(PurePosixPath(*components).as_posix())
    return tuple(dict.fromkeys(accepted))


def _pathspecs(paths: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(f":(literal){path}" for path in paths)


def _scoped_args(paths: tuple[str, ...]) -> tuple[str, ...]:
    return ("--", *_pathspecs(paths)) if paths else ()


def _decode(data: bytes) -> str:
    return data.decode("utf-8", "replace")


def _untracked_patch(target: Path, paths: tuple[str, ...]) -> str:
    listed = _git(
        target,
        "ls-files",
        "--others",
        "--exclude-standard",
        "-z",
        *_scoped_args(paths),
    ).stdout
    patches: list[str] = []
    for raw_path in listed.split(b"\0"):
        if not raw_path:
            continue
        relative = _decode(raw_path)
        result = _git(
            target,
            "diff",
            "--no-index",
            "--no-ext-diff",
            "--no-textconv",
            "--binary",
            "--",
            "/dev/null",
            relative,
            check=False,
        )
        # git diff --no-index returns 1 when it found a difference.
        if result.returncode not in (0, 1):
            detail = _decode(result.stderr).strip()
            raise ScopeResolutionError(detail or f"Cannot diff untracked file {relative}")
        patches.append(_decode(result.stdout))
    return "".join(patches)


def _working_diff(target: Path, paths: tuple[str, ...]) -> str:
    tracked = _git(
        target,
        "diff",
        "--no-ext-diff",
        "--no-textconv",
        "--binary",
        "HEAD",
        *_scoped_args(paths),
    ).stdout
    return _decode(tracked) + _untracked_patch(target, paths)


def _resolve_commit(target: Path, reference: str) -> str:
    if not reference or reference.startswith("-") or "\x00" in reference:
        raise ScopeResolutionError(f"Invalid Git ref: {reference!r}")
    result = _git(
        target,
        "rev-parse",
        "--verify",
        "--end-of-options",
        f"{reference}^{{commit}}",
        check=False,
    )
    if result.returncode:
        raise ScopeResolutionError(f"Cannot resolve Git ref {reference!r} to a commit")
    return _decode(result.stdout).strip()


def _resolve_or_fetch_branch(target: Path, reference: str) -> str:
    result = _git(target, "rev-parse", "--verify", "--end-of-options", f"{reference}^{{commit}}", check=False)
    if result.returncode:
        remote_ref = f"refs/heads/{reference.removeprefix('refs/heads/')}"
        _git(target, "fetch", "--no-tags", _origin(target), remote_ref)
        result = _git(target, "rev-parse", "--verify", "--end-of-options", "FETCH_HEAD^{commit}")
    return _decode(result.stdout).strip()


def _ensure_commit(target: Path, oid: str, *, fetch_ref: str | None = None) -> str:
    if not re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", oid):
        raise ScopeResolutionError(f"Invalid Git commit ID from provider: {oid!r}")
    result = _git(target, "cat-file", "-e", f"{oid}^{{commit}}", check=False)
    if result.returncode:
        remote = _origin(target)
        _git(target, "fetch", "--no-tags", remote, fetch_ref or oid)
        result = _git(target, "cat-file", "-e", f"{oid}^{{commit}}", check=False)
    if result.returncode:
        raise ScopeResolutionError(f"Required commit is unavailable locally: {oid}")
    return oid


def _merge_base(target: Path, base: str, head: str) -> str:
    result = _git(target, "merge-base", base, head, check=False)
    if result.returncode:
        raise ScopeResolutionError("The selected base and head have no merge base")
    return _decode(result.stdout).strip()


def _commit_diff(target: Path, base: str, head: str, paths: tuple[str, ...]) -> str:
    ancestor = _merge_base(target, base, head)
    result = _git(
        target,
        "diff",
        "--no-ext-diff",
        "--no-textconv",
        "--binary",
        ancestor,
        head,
        *_scoped_args(paths),
    )
    return _decode(result.stdout)


def resolve_scope(
    target: str | Path,
    request: ScopeRequest,
    *,
    cwd: Path | None = None,
    provider: PullRequestProvider | None = None,
) -> ResolvedScope:
    """Resolve requested paths, revisions, context source and selected diff."""
    root = resolve_target(target, cwd=cwd)
    paths = validate_scope_paths(root, request.paths)
    normalized = request
    kind = request.kind
    has_explicit_refs = request.base_ref is not None or request.head_ref is not None
    if kind in {"repository", "paths", "changes"} and (has_explicit_refs or request.pull_request is not None):
        raise ScopeResolutionError(f"Scope {kind!r} cannot be combined with ref or PR selectors")
    if kind == "repository" and paths:
        raise ScopeResolutionError("A repository-wide scope cannot also select --path values")
    if kind in {"branch", "branch_changes"} and (request.head_ref is not None or request.pull_request is not None):
        raise ScopeResolutionError(f"Scope {kind!r} cannot be combined with --head or --pr")
    if kind == "comparison" and request.pull_request is not None:
        raise ScopeResolutionError("Explicit comparisons cannot be combined with --pr")
    if kind == "pull_request" and (has_explicit_refs):
        raise ScopeResolutionError("Pull request scope cannot be combined with explicit refs")
    if kind == "paths" and not paths:
        raise ScopeResolutionError("Path-only scope requires at least one --path")

    if kind in {"repository", "paths"}:
        return ResolvedScope(
            request=normalized,
            head=ResolvedSource(side="head", kind="working_tree"),
        )
    if kind == "changes":
        head = _resolve_commit(root, "HEAD")
        return ResolvedScope(
            request=normalized,
            base=ResolvedSource(side="base", kind="git_revision", reference="HEAD", revision=head),
            head=ResolvedSource(side="head", kind="working_tree"),
            diff=_working_diff(root, paths),
        )
    if kind in {"branch", "branch_changes"}:
        base_ref = request.base_ref
        fetched_default = base_ref is None
        if base_ref is None:
            if provider is None:
                raise ScopeResolutionError(
                    "A GitHub provider is required to resolve the default branch; choose --base REF"
                )
            try:
                base_ref = provider.default_branch(root)
            except ScopeResolutionError as exc:
                raise ScopeResolutionError(
                    f"Cannot resolve configured default branch; choose --base REF: {exc}"
                ) from exc
        try:
            base = _resolve_or_fetch_branch(root, base_ref) if fetched_default else _resolve_commit(root, base_ref)
        except ScopeResolutionError as exc:
            if fetched_default:
                raise ScopeResolutionError(
                    f"Cannot resolve configured default branch; choose --base REF: {exc}"
                ) from exc
            raise
        head = _resolve_commit(root, "HEAD")
        if kind == "branch_changes":
            ancestor = _merge_base(root, base, head)
            diff = _decode(
                _git(
                    root,
                    "diff",
                    "--no-ext-diff",
                    "--no-textconv",
                    "--binary",
                    ancestor,
                    *_scoped_args(paths),
                ).stdout
            ) + _untracked_patch(root, paths)
            head_source = ResolvedSource(side="head", kind="working_tree")
        else:
            diff = _commit_diff(root, base, head, paths)
            head_source = ResolvedSource(
                side="head", kind="git_revision", reference="HEAD", revision=head
            )
        return ResolvedScope(
            request=normalized,
            base=ResolvedSource(
                side="base",
                kind="git_revision",
                reference=base_ref,
                revision=base,
                provider=getattr(provider, "provider_id", None) if fetched_default else None,
                identity=(
                    provider.repository_identity(root)
                    if fetched_default and provider is not None
                    else None
                ),
            ),
            head=head_source,
            diff=diff,
        )
    if kind == "comparison":
        if request.base_ref is None or request.head_ref is None:
            raise ScopeResolutionError("Explicit comparisons require both --base and --head")
        base = _resolve_commit(root, request.base_ref)
        head = _resolve_commit(root, request.head_ref)
        return ResolvedScope(
            request=normalized,
            base=ResolvedSource(side="base", kind="git_revision", reference=request.base_ref, revision=base),
            head=ResolvedSource(side="head", kind="git_revision", reference=request.head_ref, revision=head),
            diff=_commit_diff(root, base, head, paths),
        )
    if kind == "pull_request":
        if request.pull_request is None:
            raise ScopeResolutionError("Pull request scope requires --pr PR")
        if provider is None:
            raise ScopeResolutionError("A GitHub provider is required to resolve --pr PR")
        pr_provider = provider
        try:
            pr = pr_provider.pull_request(root, request.pull_request)
            if pr.number != request.pull_request:
                raise ScopeResolutionError("GitHub provider returned a different pull request")
            base_oid = _ensure_commit(root, pr.base_oid, fetch_ref=pr.base_oid)
            head_oid = _ensure_commit(
                root,
                pr.head_oid,
                fetch_ref=f"refs/pull/{pr.number}/head",
            )
        except ScopeResolutionError as exc:
            raise ScopeResolutionError(
                f"Cannot resolve pull request #{request.pull_request}; choose --base REF --head REF: {exc}"
            ) from exc
        identity = f"{pr.repository}#{pr.number}"
        return ResolvedScope(
            request=normalized,
            base=ResolvedSource(side="base", kind="pull_request", revision=base_oid, provider="github", identity=identity),
            head=ResolvedSource(side="head", kind="pull_request", revision=head_oid, provider="github", identity=identity),
            diff=_commit_diff(root, base_oid, head_oid, paths),
        )
    raise ScopeResolutionError(f"Unsupported scope kind: {kind}")

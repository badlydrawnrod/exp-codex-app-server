"""GitHub metadata resolution through the authenticated ``gh`` CLI."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urlparse

from ..scope_resolution import PullRequest, ScopeResolutionError


def _repository(target: Path) -> str:
    result = subprocess.run(
        ("git", "-C", str(target), "remote", "get-url", "origin"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode:
        raise ScopeResolutionError("The target has no origin remote for GitHub resolution")
    remote = result.stdout.decode("utf-8", "replace").strip()
    if remote.startswith("git@"):
        match = re.fullmatch(r"git@github\.com:([^/]+/[^/]+?)(?:\.git)?", remote)
        repository = match.group(1) if match else None
    else:
        parsed = urlparse(remote)
        pieces = parsed.path.strip("/").removesuffix(".git").split("/")
        repository = "/".join(pieces) if parsed.hostname == "github.com" and len(pieces) == 2 else None
    if not repository or repository.count("/") != 1:
        raise ScopeResolutionError("origin must identify a GitHub owner/repository URL")
    return repository


class GitHubProvider:
    """Resolve default branches and pull requests using GitHub's API."""

    provider_id = "github"

    def repository_identity(self, target: Path) -> str:
        return _repository(target)

    def _api(self, target: Path, endpoint: str) -> dict[str, object]:
        repository = _repository(target)
        try:
            result = subprocess.run(
                ("gh", "api", f"repos/{repository}" + (f"/{endpoint}" if endpoint else "")),
                cwd=target,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
        except OSError as exc:
            raise ScopeResolutionError("The gh CLI is required for GitHub scope resolution") from exc
        if result.returncode:
            detail = result.stderr.decode("utf-8", "replace").strip()
            raise ScopeResolutionError(
                f"GitHub could not resolve {endpoint}; choose an explicit --base/--head: {detail}"
            )
        try:
            value = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            raise ScopeResolutionError(f"GitHub returned invalid data for {endpoint}") from exc
        if not isinstance(value, dict):
            raise ScopeResolutionError(f"GitHub returned invalid data for {endpoint}")
        return value

    def default_branch(self, target: Path) -> str:
        value = self._api(target, "")
        branch = value.get("default_branch")
        if not isinstance(branch, str) or not branch:
            raise ScopeResolutionError("GitHub repository has no resolvable default branch")
        return branch

    def pull_request(self, target: Path, number: int) -> PullRequest:
        value = self._api(target, f"pulls/{number}")
        base = value.get("base")
        head = value.get("head")
        if not isinstance(base, dict) or not isinstance(head, dict):
            raise ScopeResolutionError(f"GitHub pull request #{number} has no base or head")
        base_oid, head_oid = base.get("sha"), head.get("sha")
        if not isinstance(base_oid, str) or not isinstance(head_oid, str):
            raise ScopeResolutionError(f"GitHub pull request #{number} has unresolved commit IDs")
        return PullRequest(_repository(target), number, base_oid, head_oid)

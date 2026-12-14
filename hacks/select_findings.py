"""Select findings from a saved review artifact and emit provisional JSON."""

from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from exp_codex_app_server.review_contract import Finding, Severity
from exp_codex_app_server.review_session import SessionResult
from review_artifact import ReviewArtifact, load_artifact
from source_artifact import _session_digest


SEVERITIES: tuple[Severity, ...] = ("info", "low", "medium", "high")


def _canonical_finding(finding: Finding) -> str:
    return json.dumps(finding.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


def _run_id(reviewers: list[str]) -> str:
    """Identify this artifact's run by its unique lens membership, not display position."""
    canonical = json.dumps(sorted(reviewers), separators=(",", ":"))
    return sha256(canonical.encode("utf-8")).hexdigest()


def _source_evidence(
    artifact: ReviewArtifact,
    run_index: int,
    finding: Finding,
) -> list[dict[str, object]]:
    """Describe saved captures without resolving any path from the artifact."""
    session = artifact.intent.session
    bound = (
        artifact.source_session_id == artifact.session_id
        and artifact.sources.session_digest == _session_digest(session)
    )
    evidence: list[dict[str, object]] = []
    for location in finding.locations:
        matching = [
            capture for capture in artifact.sources.captures
            if capture.run_index == run_index and capture.location == location
        ] if bound else []
        capture = matching[0] if len(matching) == 1 else None
        evidence.append({
            "location": location.model_dump(mode="json"),
            # A digest is evidence about bytes captured earlier. Without an
            # explicitly supplied current path, it cannot establish currentness.
            # Missing or ambiguous identity is unverified, matching the source
            # resolver. This producer has no trusted current path to check.
            "status": "unverified",
            "kind": capture.kind if capture is not None else None,
            "digest": capture.digest if capture is not None else None,
            "saved_excerpt": capture.saved_excerpt if capture is not None else None,
        })
    return evidence


def build_selection(
    artifact: ReviewArtifact,
    severities: list[Severity] | tuple[Severity, ...] | None = None,
) -> dict[str, object]:
    """Build a complete-coverage selection from one saved artifact.

    Finding references are stable for the unchanged artifact, including when
    distinct findings share a title or display order changes. They are not
    durable identifiers across edits to finding content or run membership.
    """
    requested = set(severities or SEVERITIES)
    if not requested or not requested <= set(SEVERITIES):
        raise ValueError("Expected one or more supported severity values")
    ordered_severities = [severity for severity in SEVERITIES if severity in requested]
    session: SessionResult = artifact.intent.session
    items: list[dict[str, object]] = []
    run_coverage: list[dict[str, object]] = []

    for run_index, run in enumerate(session.runs, start=1):
        run_id = _run_id(run.reviewers)
        selected_count = 0
        available_count = len(run.result.findings) if run.status == "completed" else 0
        if run.status == "completed":
            occurrences: Counter[str] = Counter()
            for finding_index, finding in enumerate(run.result.findings, start=1):
                canonical = _canonical_finding(finding)
                fingerprint = sha256(canonical.encode("utf-8")).hexdigest()
                occurrences[fingerprint] += 1
                if finding.severity not in requested:
                    continue
                selected_count += 1
                evidence = _source_evidence(artifact, run_index, finding)
                captured = [item for item in evidence if item["digest"] is not None]
                kinds = {item["kind"] for item in captured}
                items.append({
                    "reference": {
                        "run_id": run_id,
                        "run_index": run_index,
                        "finding_index": finding_index,
                        "finding_id": f"{fingerprint}-{occurrences[fingerprint]}",
                    },
                    "finding": finding.model_dump(mode="json"),
                    "evidence": {
                        "source_status": "unverified",
                        "kind": next(iter(kinds)) if len(kinds) == 1 else None,
                    },
                    "source_evidence": evidence,
                })

        run_coverage.append({
            "run_id": run_id,
            "run_index": run_index,
            "reviewers": list(run.reviewers),
            "status": run.status,
            "error": run.error,
            "findings_available": available_count,
            "findings_selected": selected_count,
        })

    return {
        "format": "codex-review-selection/experimental-1",
        "session_id": str(artifact.session_id),
        "criteria": {"severities": ordered_severities},
        "intent": {
            "request": artifact.intent.request.model_dump(mode="json"),
            "reviewer": artifact.intent.reviewer,
        },
        "coverage": {
            "mode": session.mode,
            "status": session.status,
            "runs": run_coverage,
        },
        "items": items,
    }


def select_file(path: Path, severities: list[Severity] | None = None) -> dict[str, object]:
    return build_selection(load_artifact(path), severities)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path, help="saved ReviewArtifact JSON")
    parser.add_argument(
        "--severity", action="append", choices=SEVERITIES, dest="severities",
        help="include a severity (repeatable; defaults to all severities)",
    )
    args = parser.parse_args()
    try:
        selection = select_file(args.artifact, args.severities)
    except (OSError, ValueError) as error:
        print(f"select_findings: {error}", file=sys.stderr)
        return 1
    print(json.dumps(selection, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

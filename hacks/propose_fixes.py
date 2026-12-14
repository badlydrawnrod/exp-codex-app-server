"""Turn a saved finding selection into cautious, inspectable change proposals.

This consumer intentionally uses only the selection JSON and explicit
``--source LOCATION=PATH`` arguments supplied by its caller. It does not load
reviewer code, open paths named by the JSON, or write to source files. Since the
selection contains no executable patch, generated proposals restate a finding's
recommendation and leave implementation to a person.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any


SELECTION_FORMAT = "codex-review-selection/experimental-1"
PROPOSAL_FORMAT = "codex-fix-proposals/experimental-1"


class SelectionError(ValueError):
    """The input is not a supported finding selection."""


def _object(value: Any, context: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise SelectionError(f"{context} must be an object")
    return value


def validate_selection(value: Any) -> dict[str, Any]:
    selection = _object(value, "selection")
    if selection.get("format") != SELECTION_FORMAT:
        raise SelectionError(f"expected format {SELECTION_FORMAT!r}")
    if not isinstance(selection.get("session_id"), str) or not selection["session_id"]:
        raise SelectionError("selection.session_id must be a non-empty string")
    if not isinstance(selection.get("coverage"), dict):
        raise SelectionError("selection.coverage must be an object")
    runs = selection["coverage"].get("runs")
    if not isinstance(runs, list):
        raise SelectionError("selection.coverage.runs must be an array")
    if not runs:
        raise SelectionError("selection.coverage.runs must contain at least one run")
    items = selection.get("items")
    if not isinstance(items, list):
        raise SelectionError("selection.items must be an array")
    seen_references: set[tuple[int, int]] = set()
    run_indexes: set[int] = set()
    for run_index, run in enumerate(runs, 1):
        run = _object(run, f"selection.coverage.runs[{run_index - 1}]")
        if run.get("run_index") != run_index:
            raise SelectionError("coverage run indexes must be consecutive and 1-based")
        if run.get("status") not in ("completed", "failed"):
            raise SelectionError(f"coverage run {run_index} has invalid status")
        if run.get("status") == "failed" and run.get("findings_selected", 0) != 0:
            raise SelectionError(f"failed run {run_index} cannot contain selected findings")
        for count_name in ("findings_selected", "findings_available"):
            count = run.get(count_name)
            if not isinstance(count, int) or isinstance(count, bool) or count < 0:
                raise SelectionError(f"coverage run {run_index} has invalid {count_name}")
        run_indexes.add(run_index)
    for index, item in enumerate(items):
        item = _object(item, f"selection.items[{index}]")
        reference = _object(item.get("reference"), f"selection.items[{index}].reference")
        if (not isinstance(reference.get("run_index"), int) or isinstance(reference["run_index"], bool) or reference["run_index"] < 1
                or not isinstance(reference.get("finding_index"), int) or isinstance(reference["finding_index"], bool) or reference["finding_index"] < 1):
            raise SelectionError(f"selection.items[{index}].reference needs run_index and finding_index")
        if not isinstance(reference.get("finding_id"), str) or not reference["finding_id"]:
            raise SelectionError(f"selection.items[{index}].reference.finding_id must be a non-empty string")
        if not isinstance(item.get("finding"), dict):
            raise SelectionError(f"selection.items[{index}].finding must be an object")
        if not isinstance(item.get("source_evidence", []), list):
            raise SelectionError(f"selection.items[{index}].source_evidence must be an array")
        if any(not isinstance(evidence, dict) for evidence in item.get("source_evidence", [])):
            raise SelectionError(f"selection.items[{index}].source_evidence entries must be objects")
        key = (reference["run_index"], reference["finding_index"])
        if key in seen_references:
            raise SelectionError("selection item references must be unique")
        seen_references.add(key)
        if reference["run_index"] not in run_indexes:
            raise SelectionError(f"selection item refers to missing run {reference['run_index']}")
    selected_per_run: dict[int, int] = {}
    for item in items:
        run_index = item["reference"]["run_index"]
        selected_per_run[run_index] = selected_per_run.get(run_index, 0) + 1
    for run_index, run in enumerate(runs, 1):
        if run.get("findings_selected") != selected_per_run.get(run_index, 0):
            raise SelectionError(f"coverage count for run {run_index} disagrees with selection items")
        available = run.get("findings_available")
        if available < run.get("findings_selected", 0):
            raise SelectionError(f"coverage count for run {run_index} is invalid")
    available_by_run = {run["run_index"]: run["findings_available"] for run in runs}
    for item in items:
        reference = item["reference"]
        if reference["finding_index"] > available_by_run[reference["run_index"]]:
            raise SelectionError("selection item finding_index exceeds findings_available")
    return selection


def parse_source_mapping(value: str) -> tuple[str, Path]:
    """Parse an explicit location-to-file mapping; never derive paths from JSON."""
    location, separator, path = value.partition("=")
    if not separator or not location or not path:
        raise argparse.ArgumentTypeError("expected LOCATION=PATH")
    return location, Path(path).expanduser()


def _current_source_status(
    source_evidence: list[dict[str, Any]],
    supplied_paths: dict[str, Path],
) -> tuple[str, str]:
    """Compare only caller-supplied paths against saved capture digests."""
    if not source_evidence:
        return "missing", "The selection has no captured source evidence for this finding."

    by_path: dict[str, set[str]] = {}
    checks: list[str] = []
    for evidence in source_evidence:
        location = evidence.get("location")
        location = location if isinstance(location, dict) else {}
        location_path = location.get("path")
        digest = evidence.get("digest")
        if not isinstance(location_path, str) or not isinstance(digest, str):
            checks.append("missing_capture")
            continue
        by_path.setdefault(location_path, set()).add(digest)
    for location_path, digests in by_path.items():
        if len(digests) != 1:
            checks.append("ambiguous")
            continue
        digest = next(iter(digests))
        supplied_path = supplied_paths.get(location_path)
        if supplied_path is None:
            checks.append("unverified")
            continue
        try:
            current_digest = hashlib.sha256(supplied_path.read_bytes()).hexdigest()
        except OSError:
            checks.append("unavailable")
            continue
        checks.append("matches_capture" if current_digest == digest else "changed")

    if "changed" in checks:
        return "changed", "At least one explicitly supplied file differs from its saved capture."
    if "missing_capture" in checks:
        return "missing", "The selection includes a cited location with no uniquely bound saved source capture."
    if "unavailable" in checks:
        return "unavailable", "An explicitly supplied source file could not be read."
    if "ambiguous" in checks:
        return "unverified", "The same location path has conflicting captures, so the supplied file cannot be matched uniquely."
    if checks and all(status == "matches_capture" for status in checks):
        return "matches_capture", "Explicitly supplied file bytes match the saved capture digest."
    return "unverified", "No caller-supplied path verified every saved source capture."


def propose(selection: dict[str, Any], supplied_paths: dict[str, Path] | None = None) -> dict[str, Any]:
    """Produce a reviewable recommendation record without inventing code."""
    supplied_paths = supplied_paths or {}
    proposals: list[dict[str, Any]] = []
    for item in selection["items"]:
        finding = item["finding"]
        refs = item["reference"]
        evidence_items = item.get("source_evidence", [])
        current_status, current_reason = _current_source_status(evidence_items, supplied_paths)
        recommendation = finding.get("recommendation")
        evidence_text = finding.get("evidence")
        has_substantive_evidence = bool(
            isinstance(evidence_text, str) and evidence_text.strip()
        ) or any(
            isinstance(source.get("saved_excerpt"), str) and source["saved_excerpt"].strip()
            for source in evidence_items
        )
        if not isinstance(recommendation, str) or not recommendation.strip():
            proposals.append({
                "reference": refs,
                "title": finding.get("title"),
                "severity": finding.get("severity"),
                "status": "abstained",
                "proposal": None,
                "implementation": None,
                "source_status": current_status,
                "supporting_evidence": evidence_text,
                "source_evidence": evidence_items,
                "reason": "The finding contains no recommendation to ground a proposal.",
            })
            continue

        if not has_substantive_evidence:
            status = "needs_evidence"
            reason = "The selection contains no finding evidence or saved source excerpt. A digest alone does not explain the finding."
        elif current_status == "changed":
            status = "needs_re_review"
            reason = current_reason + " The saved recommendation may no longer fit the current file."
        elif current_status in ("missing", "unavailable"):
            status = "needs_evidence"
            reason = current_reason
        elif current_status == "unverified":
            status = "needs_current_source_check"
            reason = current_reason
        else:
            status = "review_required"
            reason = (
                current_reason + " A matching digest verifies the supplied file against the saved "
                "capture, but does not prove what the reviewer read or define a safe patch."
            )

        proposals.append({
            "reference": refs,
            "title": finding.get("title"),
            "severity": finding.get("severity"),
            "status": status,
            "proposal": recommendation.strip(),
            "proposal_kind": "finding_recommendation_restatement",
            "supporting_evidence": evidence_text,
            "source_status": current_status,
            "source_evidence": evidence_items,
            "implementation": None,
            "reason": reason,
        })

    coverage = selection["coverage"]
    runs = coverage["runs"]
    completed = sum(run.get("status") == "completed" for run in runs if isinstance(run, dict))
    failed = sum(run.get("status") == "failed" for run in runs if isinstance(run, dict))
    if not runs or completed == 0:
        selection_outcome = "total_failure"
    elif failed:
        selection_outcome = "partial_coverage"
    elif not selection["items"]:
        available_count = sum(
            run.get("findings_available", 0) for run in runs if isinstance(run, dict)
        )
        selection_outcome = "empty_success" if available_count == 0 else "zero_matches"
    else:
        selection_outcome = "selected_findings"

    return {
        "format": PROPOSAL_FORMAT,
        "session_id": selection["session_id"],
        "selection_outcome": selection_outcome,
        "coverage": coverage,
        "selection_criteria": selection.get("criteria"),
        "proposals": proposals,
        "limitations": [
            "This deterministic consumer restates validated finding recommendations; it does not infer or generate source-code patches.",
            "A saved capture is historical evidence. Current freshness is checked only when the caller explicitly supplies LOCATION=PATH.",
            "Finding references identify a finding within this saved selection and may change if the artifact is edited.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("selection", type=Path, help="saved selection JSON")
    parser.add_argument(
        "--source", action="append", default=[], type=parse_source_mapping, metavar="LOCATION=PATH",
        help="explicitly supply a file for read-only digest comparison; repeat for multiple locations",
    )
    args = parser.parse_args(argv)
    try:
        selection = validate_selection(json.loads(args.selection.read_text(encoding="utf-8")))
        supplied_paths = dict(args.source)
        if len(supplied_paths) != len(args.source):
            raise SelectionError("each source location may be supplied only once")
        result = propose(selection, supplied_paths)
    except (OSError, json.JSONDecodeError, SelectionError) as error:
        print(f"propose_fixes: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

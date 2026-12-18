"""Run-scoped source evidence and saved session validation."""

from pathlib import Path

import pytest

from exp_codex_app_server.review_artifact import (
    ReviewArtifactError,
    capture_session_sources,
    dumps_session,
    loads_session,
)
from exp_codex_app_server.review_contract import (
    Finding,
    ResolvedScope,
    ResolvedSource,
    ReviewRequest,
    ReviewResult,
    ReviewerRequest,
    ScopeRequest,
    SourceLocation,
)
from exp_codex_app_server.review_session import (
    ReviewRunOutcome,
    ReviewSession,
    ReviewerApplicability,
    ReviewerCoverage,
)


def make_session(target: Path, locations: list[SourceLocation]) -> ReviewSession:
    request = ReviewRequest(
        target=str(target),
        scope=ScopeRequest(kind="changes"),
        reviewers=(ReviewerRequest(reviewer="reviewer", runner="fake"),),
    )
    result = ReviewResult(
        summary="Review complete.",
        reviewer_summaries=[],
        findings=[Finding(
            title="Finding",
            severity="medium",
            description="Description",
            recommendation="Recommendation",
            reviewers=["reviewer"],
            locations=locations,
            evidence=None,
            impact=None,
            confidence="suspected",
        )],
    )
    return ReviewSession(
        request=request,
        resolved_scope=ResolvedScope(
            request=request.scope,
            head=ResolvedSource(side="head", kind="working_tree"),
        ),
        applicability=(ReviewerApplicability(reviewer="reviewer", status="applicable"),),
        coverage=(ReviewerCoverage(reviewer="reviewer", runner="fake", status="succeeded"),),
        runs=(ReviewRunOutcome(
            runner="fake",
            strategy="independent",
            reviewers=("reviewer",),
            status="completed",
            result=result,
        ),),
        status="completed",
    )


def location(path: str, start: int = 4, end: int = 4, side: str = "head") -> SourceLocation:
    return SourceLocation(path=path, side=side, start_line=start, end_line=end)


def test_capture_is_bounded_identity_aware_and_survives_source_removal(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    source = tmp_path / "src" / "module.py"
    source.write_text("one\ntwo\nthree\nfour\nfive\nsix\nseven\neight\n")
    session = make_session(tmp_path, [location("src/module.py")])

    captured = capture_session_sources(session)
    evidence = captured.runs[0].result.findings[0].locations[0].context
    assert evidence is not None
    assert evidence.status == "captured"
    assert (evidence.first_line, evidence.last_line) == (1, 7)
    assert evidence.excerpt == "one\ntwo\nthree\nfour\nfive\nsix\nseven"
    assert evidence.identity_known is False
    assert evidence.matches_reviewed_bytes == "unknown"
    source.unlink()
    assert loads_session(dumps_session(captured)) == captured


def test_capture_rejects_unsafe_missing_and_nonregular_paths(tmp_path: Path) -> None:
    (tmp_path / "inside").write_text("line\n")
    (tmp_path / "inside-link").symlink_to(tmp_path / "inside")
    (tmp_path / "directory").mkdir()
    outside = tmp_path.parent / "outside-review-file"
    outside.write_text("secret\n")
    (tmp_path / "escape").symlink_to(outside)
    session = make_session(tmp_path, [
        location("../outside-review-file"),
        location(str(outside)),
        location("escape"),
        location("inside-link", start=1, end=1),
        location("directory"),
        location("missing"),
        location("inside", start=9),
    ])

    captured = capture_session_sources(session)
    evidence = [item.context for item in captured.runs[0].result.findings[0].locations]
    assert evidence[3] is not None and evidence[3].status == "captured"
    assert evidence[3].excerpt == "line"
    unavailable = evidence[:3] + evidence[4:]
    assert all(item is not None and item.status == "unavailable" for item in unavailable)
    assert all(item.identity_known is False and item.excerpt is None for item in unavailable)


def test_unavailable_base_revision_never_uses_working_tree_content(tmp_path: Path) -> None:
    (tmp_path / "file.py").write_text("working tree secret\n")
    session = make_session(tmp_path, [location("file.py", side="base")])
    session = session.model_copy(update={
        "resolved_scope": session.resolved_scope.model_copy(update={
            "base": ResolvedSource(
                side="base",
                kind="git_revision",
                revision="0" * 40,
            )
        })
    })

    captured = capture_session_sources(session)
    evidence = captured.runs[0].result.findings[0].locations[0].context
    assert evidence is not None
    assert evidence.status == "unavailable"
    assert evidence.identity_known is True
    assert evidence.revision == "0" * 40
    assert evidence.excerpt is None


def test_versioned_json_ignores_optional_unknown_fields_and_rejects_other_major(
    tmp_path: Path,
) -> None:
    session = make_session(tmp_path, [])
    payload = loads_session(dumps_session(session)).model_dump(mode="json")
    payload["future_optional"] = {"ignored": True}
    assert loads_session(__import__("json").dumps(payload)) == session
    payload["schema_version"] = 2
    with pytest.raises(ReviewArtifactError, match="Unsupported review schema version"):
        loads_session(__import__("json").dumps(payload))


def test_json_preserves_failed_session_outcomes() -> None:
    session = make_session(Path("/target"), [])
    failed_run = session.runs[0].model_copy(update={
        "status": "failed", "result": None, "error": "runner failed"
    })
    failed = session.model_copy(update={
        "runs": (failed_run,),
        "coverage": (ReviewerCoverage(
            reviewer="reviewer", runner="fake", status="failed", reason="runner failed"
        ),),
        "status": "failed",
    })
    restored = loads_session(dumps_session(failed))
    assert restored.status == "failed"
    assert restored.runs[0].error == "runner failed"

"""Saved session pages and live completion share the validated report view."""

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import interactive_review_fastapi as server
from fastapi import HTTPException, Request
from intent_artifact import IntentRequest
from review_artifact import ReviewArtifact, capture_source

from exp_codex_app_server.html_report import render_html, render_html_fragments
from exp_codex_app_server.markdown_report import render_markdown
from exp_codex_app_server.review_contract import (
    Finding,
    ReviewerSummary,
    ReviewResult,
    SourceLocation,
)
from exp_codex_app_server.review_session import CompletedRun, SessionResult
from exp_codex_app_server.review_source import unverified


def fixture_result() -> ReviewResult:
    return ReviewResult(
        summary="Two validated findings.",
        reviewer_summaries=[ReviewerSummary(reviewer="Skeptic", summary="Reviewed.")],
        findings=[
            Finding(
                title="Low issue",
                severity="low",
                description="A low severity issue.",
                recommendation="Fix it.",
                reviewers=["Skeptic"],
                locations=[SourceLocation(path="src/example.py", side="head", start_line=3, end_line=None)],
                evidence="The checked value is absent.",
                impact="A caller receives no value.",
                confidence="established",
            ),
            Finding(
                title="High issue",
                severity="high",
                description="A high severity issue.",
                recommendation="Fix it first.",
                reviewers=["Skeptic"],
                locations=[],
                evidence=None,
                impact=None,
                confidence=None,
            ),
        ],
    )


def fixture_session() -> SessionResult:
    return SessionResult.model_validate(
        {
            "mode": "separate",
            "status": "partial",
            "runs": [
                {
                    "reviewers": ["skeptic-review"],
                    "status": "completed",
                    "result": fixture_result().model_dump(mode="json"),
                    "error": None,
                },
                {
                    "reviewers": ["grug-review"],
                    "status": "failed",
                    "result": None,
                    "error": "controlled reviewer failure",
                },
            ],
        }
    )


def fixture_artifact() -> ReviewArtifact:
    session = fixture_session()
    return ReviewArtifact.from_session(
        session=session,
        request=IntentRequest(
            target="/controlled/repository",
            scope="current_changes",
            guidance="Focus on regressions",
            lenses=["skeptic-review", "grug-review"],
        ),
        reviewer="codex-reviewer",
    )


class WebSavedReviewTests(unittest.TestCase):
    def test_interactive_partial_session_counts_only_completed_run_findings(self):
        navigation, document = render_html_fragments(fixture_session(), interactive=True)
        self.assertIn("All</span> (2)", navigation)
        self.assertIn("High</span> (1)", navigation)
        self.assertIn("Low</span> (1)", navigation)
        self.assertIn("Run 2 · grug-review · failed", document)

    def test_saved_page_uses_no_live_review_and_shares_offline_rendering(self):
        artifact = fixture_artifact()
        saved = artifact.intent.session
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / "session.json"
            artifact.write_text(fixture_artifact().model_dump_json())
            app = server.create_app(Path(directory), session_path=artifact)
            with patch.object(
                server, "run_review", side_effect=AssertionError("live review started")
            ), patch.object(
                server, "CodexReviewer", side_effect=AssertionError("Codex constructed")
            ):
                response = self.report_endpoint(app)(session=str(artifact), severity=None)

            self.assertIsNone(app.state.active_review)
            page = response.body.decode()
            offline = render_html(saved, unverified)
            for visible in (
                "Review session · partial · separate",
                "/controlled/repository",
                "Focus on regressions",
                "Run 1 · skeptic-review · completed",
                "Run 2 · grug-review · failed",
                "controlled reviewer failure",
                "<strong>Skeptic</strong> · Reviewed.",
                "High issue",
                "Low issue",
                'href="#finding-1"',
                'href="#finding-2"',
                "Unverified · no unique source identity",
            ):
                self.assertIn(visible, page)
            for visible in ("<title>Review session · partial · separate</title>", '<main id="review-document">', "</main>"):
                self.assertIn(visible, page)
            self.assertIn("<h1>Review session · partial · separate</h1>", offline)

    def test_saved_filter_zero_matches_and_invalid_artifact_are_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / "session.json"
            artifact.write_text(fixture_artifact().model_dump_json())
            app = server.create_app(Path(directory), session_path=artifact)
            endpoint = self.report_endpoint(app)
            filtered = endpoint(session=str(artifact), severity="info")
            invalid_artifact = Path(directory) / "invalid.json"
            invalid_artifact.write_text("not session JSON")
            invalid_app = server.create_app(Path(directory), session_path=invalid_artifact)
            with self.assertRaises(HTTPException) as caught:
                self.report_endpoint(invalid_app)(session=str(invalid_artifact), severity=None)

        self.assertIn("No findings match the filter", filtered.body.decode())
        self.assertIn("Original summaries (unfiltered)", filtered.body.decode())
        self.assertNotIn("High issue", filtered.body.decode())
        self.assertEqual(caught.exception.status_code, 422)
        self.assertIn("Could not load saved session", str(caught.exception.detail))

    def test_saved_capture_resolves_from_the_artifact(self):
        artifact = fixture_artifact()
        location = artifact.intent.session.runs[0].result.findings[0].locations[0]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "reviewed.py"
            source.write_text("before\nreviewed source line\nafter\n", encoding="utf-8")
            captured = capture_source(
                artifact,
                run_index=1,
                location=location,
                trusted_path=source,
                kind="pinned",
                keep_excerpt=True,
            )
            saved_path = root / "saved.json"
            saved_path.write_text(captured.model_dump_json())
            app = server.create_app(root, session_path=saved_path)
            response = self.report_endpoint(app)(session=str(saved_path), severity=None)

        page = response.body.decode()
        self.assertIn("Pinned · unavailable · saved excerpt", page)
        self.assertIn("<pre><code>after</code></pre>", page)
        self.assertIn("Pinned bytes are unavailable in this view.", page)

    def test_identical_coordinates_render_each_run_saved_excerpt(self):
        location = SourceLocation(
            path="src/shared.py", side="head", start_line=3, end_line=None
        )

        def result(reviewer: str, title: str, severity: str) -> ReviewResult:
            return ReviewResult(
                summary=f"{reviewer} run summary.",
                reviewer_summaries=[
                    ReviewerSummary(reviewer=reviewer, summary="Checked shared.py.")
                ],
                findings=[
                    Finding(
                        title=title,
                        severity=severity,
                        description=f"Finding from {reviewer}.",
                        recommendation="Inspect the cited line.",
                        reviewers=[reviewer],
                        locations=[location],
                        evidence=None,
                        impact=None,
                        confidence=None,
                    )
                ],
            )

        session = SessionResult(
            mode="separate",
            status="completed",
            runs=[
                CompletedRun(
                    reviewers=["skeptic-review"],
                    status="completed",
                    result=result("Skeptic", "Skeptic finding", "low"),
                    error=None,
                ),
                CompletedRun(
                    reviewers=["grug-review"],
                    status="completed",
                    result=result("Grug", "Grug finding", "high"),
                    error=None,
                ),
            ],
        )
        artifact = ReviewArtifact.from_session(
            session=session,
            request=IntentRequest(
                target="/controlled/repository",
                scope="current_changes",
                guidance="Compare independent observations",
                lenses=["skeptic-review", "grug-review"],
            ),
            reviewer="codex-reviewer",
        )

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first_source = root / "first.py"
            second_source = root / "second.py"
            first_source.write_text("one\ntwo\nSKEPTIC_CAPTURE_ONLY\nfour\n", encoding="utf-8")
            second_source.write_text("one\ntwo\nGRUG_CAPTURE_ONLY\nfour\n", encoding="utf-8")
            artifact = capture_source(
                artifact,
                run_index=1,
                location=location,
                trusted_path=first_source,
                kind="pinned",
                keep_excerpt=True,
            )
            artifact = capture_source(
                artifact,
                run_index=2,
                location=location,
                trusted_path=second_source,
                kind="pinned",
                keep_excerpt=True,
            )
            saved_path = root / "saved.json"
            saved_path.write_text(artifact.model_dump_json())
            # Rendering must use the bound saved excerpts; no original source
            # path is supplied to the app and both capture files are removed.
            first_source.unlink()
            second_source.unlink()
            app = server.create_app(root, session_path=saved_path)
            response = self.report_endpoint(app)(session=str(saved_path), severity=None)

        page = response.body.decode()
        first_heading = page.index('id="run-1"')
        second_heading = page.index('id="run-2"')
        first_run = page[first_heading:second_heading]
        second_run = page[second_heading:]
        self.assertIn("SKEPTIC_CAPTURE_ONLY", first_run)
        self.assertNotIn("GRUG_CAPTURE_ONLY", first_run)
        self.assertIn("GRUG_CAPTURE_ONLY", second_run)
        self.assertNotIn("SKEPTIC_CAPTURE_ONLY", second_run)
        self.assertIn("Run 1 · skeptic-review · completed", first_run)
        self.assertIn("Run 2 · grug-review · completed", second_run)

    def test_controlled_live_completion_matches_saved_and_offline_views(self):
        result = fixture_result()
        saved = fixture_session()
        app = server.create_app(Path.cwd())

        async def controlled_review(_reviewer, **_kwargs):
            return result

        async def get_events():
            endpoint = self.start_endpoint(app)
            response = await endpoint(self.request({"reviewers": {"skeptic": True}}))
            return "".join([message async for message in response.body_iterator])

        with patch.object(server, "run_review", controlled_review):
            events = asyncio.run(get_events())
            self.assertIsNone(app.state.active_review)

        navigation_patch = self.patch_elements(events, "#findings-navigation")
        self.assertIn('aria-label="Filter findings by severity"', navigation_patch)
        for severity in ("all", "high", "medium", "low", "info"):
            with self.subTest(severity=severity):
                button = next(
                    (line for line in navigation_patch.splitlines() if f">{severity.title()}<" in line),
                    None,
                )
                self.assertIsNotNone(button, f"missing {severity} filter control")
                self.assertIn("data-on:click=", button)
                self.assertIn(f"<span>{severity.title()}</span>", button)
                self.assertIn("$severity =", button)
                self.assertIn("$selectedFinding =", button)

        # The server's live connection emits the same finding markup through
        # Datastar patches that a saved session returns as a standalone page.
        saved_html = render_html(saved, unverified)
        for visible in (
            "High issue",
            "Low issue",
            "<strong>Skeptic</strong> · Reviewed.",
            'id="finding-1"',
            'id="finding-2"',
        ):
            self.assertIn(visible, events)
            self.assertIn(visible, saved_html)
        self.assertIn('"findingCounts":{"all":2,"high":1,"medium":0,"low":1,"info":0}', events)
        self.assertIn("Unverified · no unique source identity", events)
        self.assertRegex(events, r'<article id="finding-1"[^\n]*data-show=.*low')
        self.assertRegex(events, r'<article id="finding-2"[^\n]*data-show=.*high')
        self.assertNotIn("<main>", events)

        markdown = render_markdown(saved, unverified)
        self.assertIn("High issue", markdown)
        self.assertIn("Low issue", markdown)
        self.assertIn("Unverified · no unique source identity", markdown)

    @staticmethod
    def report_endpoint(app):
        return next(route.endpoint for route in app.routes if getattr(route, "path", None) == "/")

    @staticmethod
    def patch_elements(events: str, selector: str) -> str:
        """Return the HTML payload from a specific Datastar element patch."""
        for event in events.split("\n\n"):
            if f"data: selector {selector}\n" not in event:
                continue
            return "\n".join(
                line.removeprefix("data: elements ")
                for line in event.splitlines()
                if line.startswith("data: elements ")
            )
        raise AssertionError(f"missing Datastar patch for {selector}")

    @staticmethod
    def start_endpoint(app):
        return next(route.endpoint for route in app.routes if getattr(route, "path", None) == "/reviews")

    @staticmethod
    def request(payload: dict) -> Request:
        body = json.dumps(payload).encode()
        scope = {
            "type": "http", "method": "POST", "path": "/reviews",
            "raw_path": b"/reviews", "query_string": b"",
            "headers": [(b"content-type", b"application/json")],
            "server": ("testserver", 80), "client": ("testclient", 123), "scheme": "http",
        }

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        return Request(scope, receive)


if __name__ == "__main__":
    unittest.main()

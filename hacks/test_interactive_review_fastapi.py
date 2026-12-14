"""Focused lifecycle checks for the interactive review SSE endpoint."""

import asyncio
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException, Request

import interactive_review_fastapi as server
from exp_codex_app_server.review_contract import Finding, ReviewResult, ReviewerSummary


def sample_review() -> ReviewResult:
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
                locations=[],
                evidence=None,
                impact=None,
                confidence=None,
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


class InteractiveReviewLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def run_stream(self, run_review):
        app = server.create_app(Path.cwd())
        session = server.ReviewSession("review-1", ["skeptic-review"], "repository")
        app.state.active_review = session
        with patch.object(server, "run_review", run_review):
            messages = [
                message
                async for message in server.review_events(session, Path.cwd(), app)
            ]
        return app, messages

    async def test_normal_completion_updates_report_and_navigation_together(self):
        async def complete(_reviewer, **_kwargs):
            return sample_review()

        app, messages = await self.run_stream(complete)
        stream = "".join(messages)

        self.assertIsNone(app.state.active_review)
        self.assertIn('signals {"status":"complete"', stream)
        self.assertIn('"findingCounts":{"all":2,"high":1,"medium":0,"low":1,"info":0}', stream)
        self.assertIn('selector #findings-navigation', stream)
        self.assertIn('selector #review-document', stream)
        self.assertIn('href="#finding-1"', stream)
        self.assertIn('id="finding-1"', stream)
        self.assertIn("High issue", stream)

    async def test_review_failure_clears_findings_and_returns_to_idle_controls(self):
        async def fail(_reviewer, **_kwargs):
            raise RuntimeError("simulated review failure")

        app, messages = await self.run_stream(fail)
        stream = "".join(messages)

        self.assertIsNone(app.state.active_review)
        self.assertIn('signals {"status":"failed"', stream)
        self.assertIn('"findingCounts":{"all":0,"high":0,"medium":0,"low":0,"info":0}', stream)
        self.assertIn("Review failed", stream)
        self.assertIn("simulated review failure", stream)
        self.assertIn('data-on:click="@post(\'/reviews\')"', stream)

    async def test_cancel_endpoint_interrupts_turn_and_renders_terminal_state(self):
        app = server.create_app(Path.cwd())
        session = server.ReviewSession("review-1", ["skeptic-review"], "repository")
        app.state.active_review = session
        interrupted = asyncio.Event()

        class Turn:
            async def interrupt(self):
                interrupted.set()

        async def pending(reviewer, **_kwargs):
            await reviewer.on_turn(Turn())
            await interrupted.wait()
            raise server.ReviewInterrupted("Review was cancelled")

        cancel_endpoint = next(
            route.endpoint
            for route in app.routes
            if getattr(route, "path", None) == "/reviews/{review_id}/cancel"
        )
        with patch.object(server, "run_review", pending):
            stream = server.review_events(session, Path.cwd(), app)
            await anext(stream)
            await anext(stream)
            await anext(stream)
            response = await cancel_endpoint("review-1")
            tail = "".join([message async for message in stream])

        self.assertEqual(response, {"status": "cancellation requested"})
        self.assertIn('signals {"status":"cancelled"', tail)
        self.assertIn("Review cancelled", tail)
        self.assertIsNone(app.state.active_review)

    async def test_disconnect_interrupts_review_and_releases_concurrent_start_lock(self):
        app = server.create_app(Path.cwd())
        session = server.ReviewSession("review-1", ["skeptic-review"], "repository")
        app.state.active_review = session
        interrupted = asyncio.Event()
        turn_ready = asyncio.Event()

        class Turn:
            async def interrupt(self):
                interrupted.set()

        async def pending(reviewer, **_kwargs):
            await reviewer.on_turn(Turn())
            turn_ready.set()
            try:
                await asyncio.Future()
            except asyncio.CancelledError:
                raise

        with patch.object(server, "run_review", pending):
            stream = server.review_events(session, Path.cwd(), app)
            await anext(stream)
            await anext(stream)
            await anext(stream)
            await asyncio.wait_for(turn_ready.wait(), timeout=1)
            self.assertIsInstance(session.turn, Turn)
            self.assertFalse(session.cancel_requested)
            with self.assertRaises(HTTPException) as error:
                await self.start_endpoint(app)(self.request({}))
            self.assertEqual(error.exception.status_code, 409)

            # Closing the generator represents the client dropping its SSE
            # connection (for example during a refresh or navigation away).
            await stream.aclose()

        self.assertTrue(interrupted.is_set())
        self.assertIsNone(app.state.active_review)
        response = await self.start_endpoint(app)(self.request({}))
        self.assertEqual(response.media_type, "text/event-stream")
        self.assertIsNotNone(app.state.active_review)
        with patch.object(server, "run_review", pending):
            await anext(response.body_iterator)
            await response.body_iterator.aclose()
        self.assertIsNone(app.state.active_review)

    @staticmethod
    def start_endpoint(app):
        return next(
            route.endpoint
            for route in app.routes
            if getattr(route, "path", None) == "/reviews"
        )

    @staticmethod
    def request(payload: dict) -> Request:
        import json

        body = json.dumps(payload).encode()
        scope = {
            "type": "http",
            "method": "POST",
            "path": "/reviews",
            "raw_path": b"/reviews",
            "query_string": b"",
            "headers": [(b"content-type", b"application/json")],
            "server": ("testserver", 80),
            "client": ("testclient", 123),
            "scheme": "http",
        }

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        return Request(scope, receive)


if __name__ == "__main__":
    unittest.main()

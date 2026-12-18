"""Focused lifecycle checks for the interactive review SSE endpoint."""

import asyncio
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException, Request
from starlette.requests import ClientDisconnect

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

    async def test_cancel_before_start_and_during_work(self):
        async with asyncio.timeout(2):
            for before_start in (True, False):
                app = server.create_app()
                started = asyncio.Event()
                cleaned = asyncio.Event()

                async def pending(_reviewer, **kwargs):
                    try:
                        await kwargs["on_activity"]("Review underway")
                        started.set()
                        await asyncio.Future()
                    finally:
                        cleaned.set()

                response = await self.start_endpoint(app)(self.request({}))
                stream = response.body_iterator
                with patch.object(server, "run_review", pending):
                    await anext(stream)
                    if not before_start:
                        await started.wait()
                    reply = await self.cancel_endpoint(app)(app.state.active_review.id)
                    tail = "".join([message async for message in stream])

                self.assertEqual(reply, {"status": "cancellation requested"})
                self.assertEqual(started.is_set(), not before_start)
                self.assertEqual(cleaned.is_set(), not before_start)
                self.assertIn('signals {"status":"cancelled"', tail)
                self.assertNotIn('signals {"status":"complete"', tail)
                self.assertIn("Review cancelled", tail)
                self.assertIn("Start review", tail)
                self.assertIsNone(app.state.active_review)

    async def test_cancellation_cannot_replace_a_finished_result(self):
        app = server.create_app()
        response = await self.start_endpoint(app)(self.request({}))
        stream = response.body_iterator
        with patch.object(server, "run_review", return_value=sample_review()):
            await anext(stream)
            session = app.state.active_review
            await session.task
            with self.assertRaises(HTTPException) as error:
                await self.cancel_endpoint(app)(session.id)
            self.assertEqual(error.exception.status_code, 409)
            tail = "".join([message async for message in stream])
        self.assertIn('signals {"status":"complete"', tail)
        self.assertIsNone(app.state.active_review)

    async def test_disconnect_during_send_releases_review_even_before_first_patch(self):
        app = server.create_app()
        for failed_send in ("http.response.start", "http.response.body"):
            with self.subTest(failed_send=failed_send):
                request = self.request({})
                response = await self.start_endpoint(app)(request)
                request.scope["asgi"] = {"spec_version": "2.4"}

                async def send(event):
                    if event["type"] == failed_send:
                        raise OSError("disconnected")

                with patch.object(server, "run_review"), self.assertRaises(ClientDisconnect):
                    await response(request.scope, request.receive, send)
                self.assertIsNone(app.state.active_review)

    async def test_disconnect_waits_for_cleanup_before_restart(self):
        app = server.create_app()
        request = self.request({})
        response = await self.start_endpoint(app)(request)
        request.scope["asgi"] = {"spec_version": "2.3"}
        progress = asyncio.Event()
        cleaning = asyncio.Event()
        release = asyncio.Event()
        cleaned = asyncio.Event()

        async def pending(_reviewer, **kwargs):
            try:
                await kwargs["on_activity"]("Review underway")
                await asyncio.Future()
            finally:
                cleaning.set()
                await release.wait()
                cleaned.set()

        async def send(event):
            if b"Review underway" in event.get("body", b""):
                progress.set()

        async def receive():
            await progress.wait()
            return {"type": "http.disconnect"}

        with patch.object(server, "run_review", pending):
            async with asyncio.timeout(2):
                streaming = asyncio.create_task(response(request.scope, receive, send))
                await cleaning.wait()
                try:
                    with self.assertRaises(HTTPException) as error:
                        await self.start_endpoint(app)(self.request({}))
                    self.assertEqual(error.exception.status_code, 409)
                finally:
                    release.set()
                await streaming
                self.assertTrue(cleaned.is_set())
                self.assertIsNone(app.state.active_review)

                restarted = await self.start_endpoint(app)(self.request({}))
                self.assertEqual(restarted.media_type, "text/event-stream")
                await anext(restarted.body_iterator)
                await restarted.body_iterator.aclose()
                self.assertIsNone(app.state.active_review)

    @staticmethod
    def cancel_endpoint(app):
        return next(
            route.endpoint
            for route in app.routes
            if getattr(route, "path", None) == "/reviews/{review_id}/cancel"
        )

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

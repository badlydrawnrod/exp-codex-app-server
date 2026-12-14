"""Observe and cancel one review without exposing a provider handle."""

import asyncio
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import codex_reviewer
from exp_codex_app_server.review_operation import run_review
from pyproject_reviewer import review_pyproject
from review_threads_json import perform_run
from test_review_contract import TWO_LENS_REVIEW
from test_review_json import completion, message


class ReviewOperationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = self.enterContext(patch.object(codex_reviewer, "AsyncCodex")).return_value
        self.enterContext(patch.object(codex_reviewer, "discover_bundled_skills", return_value=[]))
        self.turn = SimpleNamespace(interrupt=AsyncMock())
        self.start = AsyncMock(return_value=self.turn)
        self.client.__aenter__.return_value.thread_start = AsyncMock(
            return_value=SimpleNamespace(turn=self.start)
        )

    def review(self, **options):
        return run_review(
            codex_reviewer.CodexReviewer(),
            repo_path=Path.cwd(),
            lenses=["grug-review", "skeptic-review"],
            **options,
        )

    async def test_progress_is_optional_and_separate_from_the_result(self):
        async def stream():
            yield message(json.dumps(TWO_LENS_REVIEW))
            yield completion()

        self.turn.stream = stream
        for reviewer, lenses in (
            (codex_reviewer.CodexReviewer(), ["grug-review", "skeptic-review"]),
            (review_pyproject, ["toml-syntax"]),
        ):
            with self.subTest(reviewer=reviewer):
                activity = AsyncMock()
                plain = await run_review(reviewer, repo_path=Path.cwd(), lenses=lenses)
                observed = await run_review(
                    reviewer, repo_path=Path.cwd(), lenses=lenses, on_activity=activity
                )
                self.assertEqual(plain, observed)
                self.assertTrue(activity.await_args_list)
                for call in activity.await_args_list:
                    self.assertIsInstance(call.args[0], str)
        self.turn.interrupt.assert_not_awaited()

    async def test_observer_errors_reach_the_caller(self):
        activity = AsyncMock(side_effect=RuntimeError("observer failed"))
        with self.assertRaisesRegex(RuntimeError, "observer failed"):
            await self.review(on_activity=activity)
        self.start.assert_not_awaited()

    async def test_cancel_before_first_event_does_not_start_codex(self):
        activity = AsyncMock()
        task = asyncio.create_task(self.review(on_activity=activity))
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        activity.assert_not_awaited()
        self.client.__aenter__.assert_not_awaited()

    async def test_cancel_during_initialisation_closes_client_without_a_turn(self):
        started = asyncio.Event()
        closed = asyncio.Event()

        async def initialise(*_args):
            started.set()
            await closed.wait()
            raise RuntimeError("client closed during initialisation")

        self.client.__aenter__.side_effect = initialise
        self.client.close = AsyncMock(side_effect=closed.set)
        task = asyncio.create_task(self.review())
        await asyncio.wait_for(started.wait(), timeout=1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.client.close.assert_awaited_once()
        self.start.assert_not_awaited()

    async def test_cancel_during_launch_closes_a_client_that_arrives_late(self):
        launching = asyncio.Event()
        first_close = asyncio.Event()

        async def launch(*_args):
            launching.set()
            await first_close.wait()
            return self.client

        self.client.__aenter__.side_effect = launch
        self.client.close = AsyncMock(side_effect=first_close.set)
        task = asyncio.create_task(self.review())
        await asyncio.wait_for(launching.wait(), timeout=1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.client.__aexit__.assert_awaited_once()
        self.start.assert_not_awaited()

    async def test_session_cancels_a_pending_review_without_a_result(self):
        waiting = asyncio.Event()

        async def stream():
            waiting.set()
            await asyncio.Future()
            yield completion()

        self.turn.stream = stream
        task = asyncio.create_task(perform_run(Path.cwd(), ["grug-review"], "repository", ""))
        await asyncio.wait_for(waiting.wait(), timeout=1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.turn.interrupt.assert_awaited_once()
        self.client.__aexit__.assert_awaited_once()

    async def test_cancel_discards_an_answer_and_interrupts_before_client_exit(self):
        waiting = asyncio.Event()
        order = []

        async def stream():
            try:
                yield message(json.dumps(TWO_LENS_REVIEW))
                waiting.set()
                await asyncio.Future()
            finally:
                order.append("stream closed")

        async def interrupt():
            order.append("interrupt")
            raise RuntimeError("connection lost")

        self.turn.stream = stream
        self.turn.interrupt.side_effect = interrupt
        self.client.__aexit__.side_effect = lambda *_: order.append("client closed")
        task = asyncio.create_task(self.review())
        await asyncio.wait_for(waiting.wait(), timeout=1)
        with (
            self.assertLogs("codex_reviewer", level="ERROR"),
            self.assertRaises(asyncio.CancelledError),
        ):
            task.cancel()
            await task
        self.assertEqual(order, ["stream closed", "interrupt", "client closed"])


if __name__ == "__main__":
    unittest.main()

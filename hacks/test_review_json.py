"""Exercise the JSON CLI through the operation with a controlled Codex stream."""

import io
import json
import logging
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from openai_codex import Sandbox
from openai_codex.models import ItemCompletedNotification, Notification, TurnCompletedNotification

import codex_reviewer
import review_json
from exp_codex_app_server.review_contract import review_schema
from test_review_contract import EMPTY_REVIEW, TWO_LENS_REVIEW


def message(text, phase="final_answer"):
    event = ItemCompletedNotification.model_validate({
        "threadId": "thread", "turnId": "turn", "completedAtMs": 1,
        "item": {"type": "agentMessage", "text": text, "phase": phase, "id": "message"},
    })
    return Notification("item/completed", event)


def completion(status="completed"):
    event = TurnCompletedNotification.model_validate({
        "threadId": "thread",
        "turn": {"id": "turn", "items": [], "status": status},
    })
    return Notification("turn/completed", event)


class ReviewJsonCliTests(unittest.TestCase):
    def run_cli(self, events, *args):
        async def stream():
            for event in events:
                yield event

        stdout, stderr = io.StringIO(), io.StringIO()
        self.turn = AsyncMock(return_value=SimpleNamespace(stream=stream))
        self.start = AsyncMock(return_value=SimpleNamespace(turn=self.turn))
        with (
            patch.object(codex_reviewer, "AsyncCodex") as sdk,
            patch.object(codex_reviewer, "discover_bundled_skills") as discover,
            patch.object(sys, "argv", ["review_json.py", ".", *args]),
            patch.object(logging.root, "handlers", []),
            patch.object(logging.root, "level", logging.INFO),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            sdk.return_value.__aenter__.return_value.thread_start = self.start
            discover.return_value = ["first skill", "second skill"]
            code = review_json.main()
            self.discovery = discover.await_args
        return code, stdout.getvalue(), stderr.getvalue()

    def test_request_and_attributed_review_cross_the_boundary(self):
        code, stdout, stderr = self.run_cli(
            [message(json.dumps(TWO_LENS_REVIEW)), completion()],
            "--reviewer", "grug-review", "--reviewer", "skeptic-review",
            "--scope", "current_changes", "--guidance", "Focus on request handling",
        )
        self.assertEqual(code, 0, stderr)
        self.assertEqual(json.loads(stdout), TWO_LENS_REVIEW)
        self.assertIn("Reviewing", stderr)
        self.assertEqual(self.discovery.args[-1], ["grug-review", "skeptic-review"])
        self.assertEqual(self.start.await_args.kwargs["sandbox"], Sandbox.read_only)
        self.assertEqual(self.start.await_args.kwargs["cwd"], str(Path.cwd()))
        self.assertEqual(self.turn.await_args.kwargs["output_schema"], review_schema)
        prompt, *skills = self.turn.await_args.args[0]
        self.assertEqual(skills, ["first skill", "second skill"])
        self.assertIn("current changes", prompt.text)
        self.assertIn("Focus on request handling", prompt.text)
        self.assertIn("$grug-review", prompt.text)
        self.assertIn("$skeptic-review", prompt.text)

    def test_zero_findings_is_a_success_even_for_an_unphased_response(self):
        code, stdout, stderr = self.run_cli(
            [message(json.dumps(EMPTY_REVIEW), phase=None), completion()]
        )
        self.assertEqual(code, 0, stderr)
        self.assertEqual(json.loads(stdout), EMPTY_REVIEW)

    def test_only_a_valid_response_from_a_completed_turn_reaches_stdout(self):
        valid = json.dumps(TWO_LENS_REVIEW)
        cases = {
            "malformed": [message("{"), completion()],
            "incomplete result": [message('{"summary": "incomplete"}'), completion()],
            "failed": [message(valid), completion("failed")],
            "interrupted": [message(valid), completion("interrupted")],
            "truncated": [message(valid)],
            "missing": [completion()],
            "commentary": [message(valid, "commentary"), completion()],
            "partial": [message(valid, "partial_answer"), completion()],
            "invalid final": [message(valid, None), message("{}"), completion()],
        }
        for label, events in cases.items():
            with self.subTest(case=label):
                code, stdout, stderr = self.run_cli(events)
                self.assertNotEqual(code, 0)
                self.assertEqual(stdout, "")
                self.assertIn("Review failed", stderr)


if __name__ == "__main__":
    unittest.main()

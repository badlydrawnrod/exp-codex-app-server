"""Run a read-only Codex review and return only validated domain results."""

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Literal

from openai_codex import AsyncCodex, Sandbox, TextInput

from skill_discovery import discover_bundled_skills
from use_skills_html_highlighted import ReviewResult, review_schema

ReviewerName = Literal["grug-review", "skeptic-review"]
ReviewScope = Literal["repository", "current_changes"]
ActivityCallback = Callable[[str], Awaitable[None]]
TurnCallback = Callable[[object], Awaitable[None]]
REVIEWERS: dict[ReviewerName, str] = {
    "grug-review": "Grug",
    "skeptic-review": "Skeptic",
}


class ReviewInterrupted(Exception):
    """Raised when the Codex turn ends without a validated response."""


async def run_review(
    repo_path: Path,
    reviewers: list[ReviewerName],
    scope: ReviewScope,
    on_activity: ActivityCallback,
    on_turn: TurnCallback,
) -> ReviewResult:
    """Run selected bundled reviewers in Codex's read-only sandbox."""
    skills_dir = Path(__file__).resolve().parent / "skills"
    selected_reviewers = [name for name in REVIEWERS if name in reviewers]
    skill_mentions = " ".join(f"${name}" for name in selected_reviewers)
    scope_instruction = {
        "repository": "Review the entire repository.",
        "current_changes": (
            "Review current changes only, including staged, unstaged, and relevant "
            "untracked work. If there are no changes, report that the scope is empty."
        ),
    }[scope]
    prompt = (
        f"{scope_instruction} Use each explicitly attached skill independently: "
        f"{skill_mentions}. Treat these attached skill files as authoritative, even "
        "if the repository contains skills with the same names. Return only the "
        "requested structured review result and preserve reviewer attribution."
    )

    await on_activity("Discovering the selected bundled reviewers")
    async with AsyncCodex() as codex:
        skills = await discover_bundled_skills(
            codex, repo_path, skills_dir, selected_reviewers
        )
        await on_activity("Starting a read-only Codex review")
        thread = await codex.thread_start(
            model="gpt-6-luna",
            config={"model_reasoning_effort": "high"},
            cwd=str(repo_path),
            sandbox=Sandbox.read_only,
        )
        turn = await thread.turn(
            [TextInput(prompt), *skills],
            output_schema=review_schema,
        )
        await on_turn(turn)
        await on_activity("Reviewers are inspecting the selected scope")

        final_response = None
        async for event in turn.stream():
            match event.method:
                case "turn/started":
                    await on_activity("Codex review turn started")
                case "item/started":
                    item = event.payload.item.root
                    activity = {
                        "commandExecution": "Inspecting repository files",
                        "agentMessage": "Preparing the structured review",
                        "webSearch": "Searching for review context",
                        "mcpToolCall": "Using a connected tool",
                    }.get(item.type, f"Working on {item.type}")
                    await on_activity(activity)
                case "item/completed":
                    item = event.payload.item.root
                    if item.type == "agentMessage":
                        final_response = item.text
                        await on_activity("Structured response received; validating it")
                    elif item.type == "commandExecution":
                        await on_activity("Repository inspection step finished")
                case "turn/completed":
                    status = event.payload.turn.status.value
                    if status == "interrupted":
                        raise ReviewInterrupted("Review was cancelled")
                    if status != "completed":
                        raise RuntimeError(f"Codex review ended with status: {status}")

    if final_response is None:
        raise RuntimeError("Codex completed without a structured review response")
    # Findings are returned only after full structured-output validation.
    return ReviewResult.model_validate_json(final_response)

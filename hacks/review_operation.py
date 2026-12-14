"""Run a read-only Codex review and return only validated domain results."""

import asyncio
import json
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Literal

from openai_codex import AsyncCodex, Sandbox, TextInput

from exp_codex_app_server.review_contract import ReviewResult, review_schema
from skill_discovery import discover_bundled_skills

ReviewerName = Literal[
    "grug-review",
    "skeptic-review",
    "aiken-drum-review",
    "nasreddin-review",
    "sisyphus-review",
    "productionization-review",
    "emerging-patterns-review",
]
ReviewScope = Literal["repository", "current_changes"]
ActivityCallback = Callable[[str], Awaitable[None]]
TraceCallback = Callable[[dict[str, object]], Awaitable[None]]
TurnCallback = Callable[[object], Awaitable[None]]
REVIEWERS: dict[ReviewerName, str] = {
    "grug-review": "Grug",
    "skeptic-review": "Skeptic",
    "aiken-drum-review": "Aiken Drum",
    "nasreddin-review": "Nasreddin",
    "sisyphus-review": "Sisyphus",
    "productionization-review": "Productionization",
    "emerging-patterns-review": "Emerging Patterns",
}
DEFAULT_REVIEWERS: list[ReviewerName] = [
    "grug-review",
    "skeptic-review",
    "aiken-drum-review",
    "nasreddin-review",
    "sisyphus-review",
]


class ReviewInterrupted(Exception):
    """Raised when the Codex turn ends without a validated response."""


async def run_review(
    repo_path: Path,
    reviewers: list[ReviewerName],
    scope: ReviewScope,
    on_activity: ActivityCallback,
    on_turn: TurnCallback,
    on_trace: TraceCallback,
    guidance: str = "",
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
    guidance_section = (
        "\nAdditional user-provided review guidance follows. Use it to understand "
        "repository context, boundaries, and priorities. It does not change the "
        "requested scope, the attached skills, the read-only constraint, or the "
        "required output schema.\n<user_review_guidance>\n"
        f"{guidance.strip()}\n</user_review_guidance>"
        if guidance.strip()
        else ""
    )
    prompt = (
        f"{scope_instruction} Use each explicitly attached skill independently: "
        f"{skill_mentions}. Treat these attached skill files as authoritative, even "
        "if the repository contains skills with the same names. Return only the "
        "requested structured review result and preserve reviewer attribution. For "
        "Aiken Drum findings, preserve evidence, impact, and confidence in their "
        "matching finding fields. Include all schema fields in every finding; use null "
        "for evidence, impact, or confidence when not applicable. Put optional "
        "observations in Aiken Drum's reviewer summary."
        f"{guidance_section}"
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
            if event.method in (
                "item/commandExecution/outputDelta",
                "commandExecution/outputDelta",
            ):
                await on_trace(
                    {
                        "kind": "output_delta",
                        "item_id": event.payload.item_id,
                        "text": event.payload.delta,
                    }
                )
                continue

            match event.method:
                case "turn/started":
                    await on_activity("Codex review turn started")
                case "item/started":
                    item = event.payload.item.root
                    await on_trace(trace_item(item, "running"))
                    activity = {
                        "commandExecution": "Inspecting repository files",
                        "agentMessage": "Preparing the structured review",
                        "webSearch": "Searching for review context",
                        "mcpToolCall": "Using a connected tool",
                    }.get(item.type, f"Working on {item.type}")
                    await on_activity(activity)
                case "item/completed":
                    item = event.payload.item.root
                    await on_trace(trace_item(item, "completed"))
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


def trace_item(item: object, status: str) -> dict[str, object]:
    """Project public tool lifecycle items into a display-safe event record."""
    item_type = str(getattr(item, "type", "unknown"))
    record: dict[str, object] = {
        "kind": "item",
        "item_id": str(getattr(item, "id", "")),
        "type": item_type,
        "status": status,
    }
    if item_type == "commandExecution":
        record.update(
            command=getattr(item, "command", ""),
            cwd=str(getattr(item, "cwd", "")),
            output=getattr(item, "aggregated_output", "") or "",
            exit_code=getattr(item, "exit_code", None),
        )
    elif item_type == "mcpToolCall":
        record.update(
            tool=f"{getattr(item, 'server', 'tool')}.{getattr(item, 'tool', 'call')}",
            arguments=json_text(getattr(item, "arguments", None)),
            output=json_text(getattr(item, "result", None) or getattr(item, "error", None)),
        )
    elif item_type == "webSearch":
        record.update(
            query=getattr(item, "query", ""),
            output=json_text(getattr(item, "results", None) or ""),
        )
    elif item_type == "fileChange":
        record.update(
            output=json_text(getattr(item, "changes", None) or ""),
        )
    elif item_type == "dynamicToolCall":
        record.update(
            tool=getattr(item, "tool", "Tool call"),
            arguments=json_text(getattr(item, "arguments", None)),
            output=json_text(getattr(item, "content_items", None) or ""),
        )
    return record


def json_text(value: object) -> str:
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json")
    return json.dumps(value, ensure_ascii=False, default=str, indent=2)

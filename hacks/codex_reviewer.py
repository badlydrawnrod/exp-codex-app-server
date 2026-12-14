"""Run a read-only Codex review and return only validated domain results."""

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

from openai_codex import AsyncCodex, AsyncTurnHandle, Sandbox, TextInput
from openai_codex.generated.v2_all import MessagePhase

from exp_codex_app_server.review_contract import ReviewResult, review_schema
from exp_codex_app_server.review_operation import ReviewRequest
from skill_discovery import discover_bundled_skills

ActivityCallback = Callable[[str], Awaitable[None]]
TraceCallback = Callable[[dict[str, object]], Awaitable[None]]
TurnCallback = Callable[[AsyncTurnHandle], Awaitable[None]]
LENSES: dict[str, str] = {
    "grug-review": "Grug",
    "skeptic-review": "Skeptic",
    "aiken-drum-review": "Aiken Drum",
    "nasreddin-review": "Nasreddin",
    "sisyphus-review": "Sisyphus",
    "productionization-review": "Productionization",
    "emerging-patterns-review": "Emerging Patterns",
}
DEFAULT_LENSES: list[str] = [
    "grug-review",
    "skeptic-review",
    "aiken-drum-review",
    "nasreddin-review",
    "sisyphus-review",
]


class ReviewInterrupted(Exception):
    """The Codex turn was interrupted."""


async def _ignore(_value: object) -> None:
    pass


@dataclass
class CodexReviewer:
    """Keep Codex turn and diagnostic callbacks local to this adapter."""

    on_activity: ActivityCallback = _ignore
    on_turn: TurnCallback = _ignore
    on_trace: TraceCallback = _ignore

    async def __call__(self, request: ReviewRequest) -> ReviewResult:
        unknown = set(request.lenses) - LENSES.keys()
        if unknown:
            raise ValueError(f"Unknown bundled lenses: {', '.join(sorted(unknown))}")
        lenses = [name for name in LENSES if name in request.lenses]
        skills_dir = Path(__file__).resolve().parent / "skills"
        await self.on_activity("Discovering the selected bundled reviewers")
        async with AsyncCodex() as codex:
            skills = await discover_bundled_skills(
                codex, request.repo_path, skills_dir, lenses
            )
            await self.on_activity("Starting a read-only Codex review")
            thread = await codex.thread_start(
                model="gpt-6-luna",
                config={"model_reasoning_effort": "high"},
                cwd=str(request.repo_path),
                sandbox=Sandbox.read_only,
            )
            turn = await thread.turn(
                [TextInput(review_prompt(request, lenses)), *skills],
                output_schema=review_schema,
            )
            await self.on_turn(turn)
            await self.on_activity("Reviewers are inspecting the selected scope")
            final_response = await self._read_response(turn)

        await self.on_activity("Structured response received; validating it")
        return ReviewResult.model_validate_json(final_response)

    async def _read_response(self, turn: AsyncTurnHandle) -> str:
        completed = False
        final_response = None
        unphased_response = None
        async for event in turn.stream():
            if event.method in (
                "item/commandExecution/outputDelta",
                "commandExecution/outputDelta",
            ):
                await self.on_trace(
                    {
                        "kind": "output_delta",
                        "item_id": event.payload.item_id,
                        "text": event.payload.delta,
                    }
                )
                continue

            match event.method:
                case "turn/started":
                    await self.on_activity("Codex review turn started")
                case "item/started":
                    item = event.payload.item.root
                    await self.on_trace(trace_item(item, "running"))
                    activity = {
                        "commandExecution": "Inspecting repository files",
                        "agentMessage": "Preparing the structured review",
                        "webSearch": "Searching for review context",
                        "mcpToolCall": "Using a connected tool",
                    }.get(item.type, f"Working on {item.type}")
                    await self.on_activity(activity)
                case "item/completed":
                    item = event.payload.item.root
                    await self.on_trace(trace_item(item, "completed"))
                    if item.type == "agentMessage":
                        # Prefer explicit final answers. Older messages may lack a phase.
                        if item.phase == MessagePhase.final_answer:
                            final_response = item.text
                        elif item.phase is None:
                            unphased_response = item.text
                    elif item.type == "commandExecution":
                        await self.on_activity("Repository inspection step finished")
                case "turn/completed":
                    status = event.payload.turn.status.value
                    if status == "interrupted":
                        raise ReviewInterrupted("Review was cancelled")
                    if status != "completed":
                        raise RuntimeError(f"Codex review ended with status: {status}")
                    completed = True

        if not completed:
            raise RuntimeError("Codex review stream ended before turn completion")
        if final_response is None:
            final_response = unphased_response
        if final_response is None:
            raise RuntimeError("Codex completed without a structured review response")
        return final_response


def review_prompt(request: ReviewRequest, lenses: list[str]) -> str:
    skill_mentions = " ".join(f"${name}" for name in lenses)
    scope_instruction = {
        "repository": "Review the entire repository.",
        "current_changes": (
            "Review current changes only, including staged, unstaged, and relevant "
            "untracked work. If there are no changes, report that the scope is empty."
        ),
    }[request.scope]
    guidance_section = (
        "\nAdditional user-provided review guidance follows. Use it to understand "
        "repository context, boundaries, and priorities. It does not change the "
        "requested scope, the attached skills, the read-only constraint, or the "
        "required output schema.\n<user_review_guidance>\n"
        f"{request.guidance.strip()}\n</user_review_guidance>"
        if request.guidance.strip()
        else ""
    )
    return (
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

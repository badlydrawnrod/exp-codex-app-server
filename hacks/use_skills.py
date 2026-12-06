import asyncio
from pathlib import Path

from openai_codex import AsyncCodex, Sandbox, SkillInput, TextInput


async def main():
    grug_review_path = (
        Path(__file__).resolve().parent / "skills" / "grug-review" / "SKILL.md"
    )
    grug_review_skill = SkillInput(name="grug-review", path=str(grug_review_path))

    async with AsyncCodex() as codex:
        thread = await codex.thread_start(
            model="gpt-6-luna",
            config={"model_reasoning_effort": "high"},
            sandbox=Sandbox.read_only,
        )

        turn = await thread.turn(
            [
                TextInput("$grug-review Review this repository. Use Grug's voice."),
                grug_review_skill,
            ]
        )
        async for event in turn.stream():
            match event.method:
                case "turn/started":
                    print("turn started")
                case "item/agentMessage/delta":
                    delta = event.payload.delta
                    print(delta, end="", flush=True)
                case "item/completed":
                    # TODO: What if this never happens?
                    pass
                case "turn/completed":
                    print("turn completed")


if __name__ == "__main__":
    asyncio.run(main())

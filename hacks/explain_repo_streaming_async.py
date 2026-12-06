import asyncio

from openai_codex import AsyncCodex, Sandbox


async def main():
    async with AsyncCodex() as codex:
        thread = await codex.thread_start(
            model="gpt-6-luna",
            config={"model_reasoning_effort": "high"},
            sandbox=Sandbox.read_only,
        )

        turn = await thread.turn("Explain this repository.")
        async for event in turn.stream():
            match event.method:
                case "turn/started":
                    print("turn started")
                case "item/agentMessage/delta":
                    delta = event.payload.delta
                    print(delta, end="", flush=True)
                case "item/completed":
                    pass
                case "turn/completed":
                    print("turn completed")


if __name__ == "__main__":
    asyncio.run(main())

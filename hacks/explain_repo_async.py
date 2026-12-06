import asyncio

from openai_codex import AsyncCodex, Sandbox


async def main():
    async with AsyncCodex() as codex:
        thread = await codex.thread_start(
            model="gpt-6-luna",
            config={"model_reasoning_effort": "high"},
            sandbox=Sandbox.read_only,
        )

        result = await thread.run("Explain this repository.")
        print(result.final_response)


if __name__ == "__main__":
    asyncio.run(main())

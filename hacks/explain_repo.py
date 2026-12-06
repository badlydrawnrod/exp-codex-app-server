from openai_codex import Codex, Sandbox


def main():
    with Codex() as codex:
        thread = codex.thread_start(
            model="gpt-6-luna",
            config={"model_reasoning_effort": "high"},
            sandbox=Sandbox.read_only,
        )
        result = thread.run("Explain this repository.")
        print(result.final_response)


if __name__ == "__main__":
    main()

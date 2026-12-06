from openai_codex import Codex


def main():
    with Codex() as codex:
        models = codex.models()
        for model in models.data:
            print(
                f"model: {model.model} display name: {model.display_name}, description: {model.description}"
            )


if __name__ == "__main__":
    main()

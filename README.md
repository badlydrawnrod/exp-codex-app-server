# exp-codex-app-server

Small experiments with the Codex app-server Python SDK. These scripts are
exploratory examples, not a supported package or production tool; APIs and
behavior may change or break.

Each script explores a specific idea. They are not intended to form a unified
application or a stable interface.

## Review a repository with bundled skills

The review script accepts the repository to review as a positional argument. It
loads the Grug and Skeptic skills relative to the script, so the skills stay the
same regardless of your current directory.

```bash
uv run --project /path/to/exp-codex-app-server \
  /path/to/exp-codex-app-server/hacks/use_skills_pydantic.py \
  /path/to/repository-to-review
```

The target repository is used as the Codex thread's working directory.

## Serve a sample review report

Run the FastAPI experiment from this checkout. It serves a checked-in,
illustrative `ReviewResult` through the existing HTML report renderer; it does
not start a Codex review.

```bash
uv run --project /path/to/exp-codex-app-server \
  /path/to/exp-codex-app-server/hacks/interactive_review_fastapi.py
```

Open <http://127.0.0.1:8000/>. The server binds to loopback by default. Use
`--repo` to choose the repository used for source excerpts, `--review` to load
another JSON `ReviewResult`, and `--theme system|light|dark` to select a theme.
The interactive report serves the pinned Datastar v1.0.4 runtime locally from
`hacks/static/`; its MIT license is included alongside the bundle.

The report also has a **Start simulated review** control. It streams a short
server-side review lifecycle over Datastar SSE, updating status, elapsed time,
agent activity, controls, and the fixture results. This is a presentation demo;
it does not run the Codex review experiment. Datastar signals and HTML patches
handle the interaction without custom browser JavaScript or a separate
client-side application state store.

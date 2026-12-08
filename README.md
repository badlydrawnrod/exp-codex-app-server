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

## Run an interactive review server

Run the FastAPI experiment from this checkout. It starts with an empty report
and lets you run the bundled Codex reviewers from the page.

```bash
uv run --project /path/to/exp-codex-app-server \
  /path/to/exp-codex-app-server/hacks/interactive_review_fastapi.py
```

Open <http://127.0.0.1:8000/>. The server binds to loopback by default. Use
`--repo` to choose the repository to review and render source excerpts, and
`--theme system|light|dark` to select a theme.
The interactive report serves the pinned Datastar v1.0.4 runtime locally from
`hacks/static/`; its MIT license is included alongside the bundle.

The report also connects the existing Codex review experiment. Select Grug,
Skeptic, or both, then choose the whole repository or current staged, unstaged,
and relevant untracked changes. **Start review** streams real Codex activity
over Datastar SSE. The operation uses a read-only sandbox and the selected
bundled skills. Findings appear only after the SDK returns a complete response
that validates as `ReviewResult`; the page shows reviewer summaries,
attribution, locations, and highlighted source excerpts. **Cancel review**
uses the SDK turn interrupt API. A second review cannot start while one is
active. This requires a working local Codex SDK authentication/runtime setup.
If the browser disconnects or refreshes during a run, the server interrupts the
review and releases the active slot; reconnecting starts from the idle page and
can start a new review.

While a review runs, the elapsed counter updates once per second, including
when Codex has not emitted a new activity event. When a run finishes, the live
report fills the page using the shared report renderer, navigation, and severity
counts; failures and cancellations show a terminal report and an empty findings
list. Datastar handles controls, status, activity, and report patches without
custom browser JavaScript or a separate client-side application state store.

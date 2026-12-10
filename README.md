# exp-codex-app-server

Small experiments with the Codex app-server Python SDK. These scripts are
exploratory examples, not a supported package or production tool; APIs and
behavior may change or break.

Each script explores a specific idea. They are not intended to form a unified
application or a stable interface.

## Review a repository with bundled skills

The review script accepts the repository to review as a positional argument. It
loads the Grug, Skeptic, and Aiken Drum skills relative to the script, so the
skills stay the same regardless of your current directory.

```bash
uv run --project /path/to/exp-codex-app-server \
  /path/to/exp-codex-app-server/hacks/use_skills_pydantic.py \
  /path/to/repository-to-review
```

The target repository is used as the Codex thread's working directory.

For machine-readable output, use the JSON-only runner. It runs all three
bundled reviewers by default, writes only the validated JSON result to stdout,
and sends progress and errors to stderr:

```bash
uv run --project /path/to/exp-codex-app-server \
  /path/to/exp-codex-app-server/hacks/review_json.py \
  /path/to/repository-to-review > review.json
```

Repeat `--reviewer grug-review`, `--reviewer skeptic-review`, or
`--reviewer aiken-drum-review` to select reviewers. Use `--scope current_changes`
to review staged, unstaged, and relevant untracked changes.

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
Skeptic, Aiken Drum, or any combination, enter a repository or directory path,
then choose the whole repository or current staged, unstaged, and relevant
untracked changes. The path field starts with the server's `--repo` directory;
it accepts an absolute path or a path beginning with `~`. **Start review**
streams real Codex activity over Datastar SSE. The operation uses a read-only
sandbox and selected bundled skills. Findings appear only after the SDK returns
a complete response that validates as `ReviewResult`; the page shows reviewer
summaries, attribution, locations, and highlighted source excerpts. Aiken Drum
findings also retain evidence, impact, and confidence. **Cancel review**
uses the SDK turn interrupt API. A second review cannot start while one is
active. This requires a working local Codex SDK authentication/runtime setup.
If the browser disconnects or refreshes during a run, the server interrupts the
review and releases the active slot; reconnecting starts from the idle page and
can start a new review.

While a review runs, the elapsed counter updates once per second, including
when Codex has not emitted a new activity event. The main panel shows a live
trace of command calls and streamed output, plus completed tool calls and
results; long output is capped for display. When a run finishes, the validated
report fills the panel using the shared report renderer, navigation, and severity
counts; failures and cancellations show a terminal report and an empty findings
list. Datastar handles controls, status, trace, and report patches without
custom browser JavaScript or a separate client-side application state store.

### What this experiment demonstrates

FastAPI and Datastar are worth taking forward for another local prototype of
this review flow. FastAPI provided a small HTTP and SSE layer around the existing
async Codex operation. Datastar handled the controls, reactive status signals,
and server-rendered HTML patches without a custom browser JavaScript layer. The
existing `ReviewResult` model and report renderer remained reusable: the live
validated result replaces the page's navigation and report through the same
renderer used for a static report.

The server owns the active review, its task and event queue, the SDK turn, and
validates the canonical result before rendering it. The browser holds only
display state such as elapsed time, activity, severity selection, and selected
finding. Datastar is visible at the presentation boundary where the server
formats its SSE events and emits HTML with Datastar attributes; the review
operation itself has no FastAPI or Datastar dependency. This is a small,
understandable coupling for the experiment, though the hand-built SSE patch
formatting and pinned runtime are places to revisit if the interface grows.

The unexpectedly involved part was lifecycle cleanup: an SSE client can
disconnect during the initial patches, before any review activity arrives, so
the server must still interrupt the SDK turn, cancel the task, and release the
single active-review slot. Focused tests use a stub operation to cover completion,
failure, cancellation, disconnect cleanup, a concurrent start, and consistent
finding navigation and counts. The Codex SDK supports turn interruption, which
backs the cancel control. No custom browser JavaScript was needed; the small
amount of client behavior is expressed with Datastar HTML attributes and
signals.

This remains an exploratory, single-process server with one active review and
no persisted review history. A disconnect abandons the run, and reconnecting
starts from an empty page. The lifecycle tests simulate SSE behavior at the app
level; an actual browser refresh/reconnect and a live authenticated Codex review
were not exercised. The evidence supports using FastAPI and Datastar for more
local experiments, but does not establish production readiness or behavior
under multiple server workers, long-lived review history, or remote access.

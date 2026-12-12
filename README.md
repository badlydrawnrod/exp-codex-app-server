# exp-codex-app-server

These experiments with the Codex app-server Python SDK explore the
[Repository Operating System](docs/philosophy.md) idea. How can a repository
give people and agents enough context to make and verify a change without
having to reconstruct earlier conversations? The scripts are exploratory
and their interfaces may change.

We're developing [small, composable review tools](docs/architecture.md#composable-review-tools).
The goal is to run a review once and reuse its findings in reports, interactive
applications and follow-up tools. The current scripts explore parts of that
workflow and still have [different JSON formats](docs/specs/SPEC.md#review-output).

## Repository commands

Use Python 3.14 or newer and uv. From the repository root, install the locked
dependencies and run the local tests.

```bash
uv sync --locked
uv run --locked python -m unittest discover -s hacks -v
```

The lifecycle tests use a stub review operation and need no Codex credentials.
Live reviews require a working local Codex setup. For contributor guidance,
start with [AGENTS.md](AGENTS.md).

## Review a repository with bundled skills

### Save your first review

With Codex configured, run this from the project root. Replace
`/path/to/repository-to-review` with the directory you want Codex to inspect.
Choose a fresh output filename if you want to keep an existing `review.json`.

```bash
uv run --locked python hacks/review_json.py /path/to/repository-to-review > review.json
```

Progress and errors appear in the terminal. On success, open `review.json`
and look for `summary`, `reviewer_summaries` and `findings`. An empty
`findings` list is a valid result.

### Inspect the Python and JSON representations

To see both representations in the terminal, run the Pydantic example.
This starts a new review.

```bash
uv run --locked python hacks/use_skills_pydantic.py /path/to/repository-to-review
```

### Compare shared and independent reviewer threads

Run two reviewers independently and save the session, including any failures.

```bash
uv run --locked python hacks/review_threads_json.py \
  /path/to/repository-to-review --mode separate \
  --reviewer grug-review --reviewer emerging-patterns-review > session.json
```

Use `--mode together` (the default) for one shared thread. Separate mode runs
one thread per reviewer concurrently with the same scope and guidance. The JSON
contains each run's status and result. Failures are included
in the output and produce a nonzero exit status, including for partial success.
Progress goes to stderr.

### Reviewer and option reference

The review scripts use the target repository as the Codex working directory
and load skills bundled with the scripts. Use `--guidance "..."` to supply
context or priorities. The five default reviewers are Grug, Skeptic, Aiken
Drum, Nasreddin and Sisyphus.

Both [JSON runners](docs/specs/SPEC.md#review-output) support the following options.

| Option | Effect |
| --- | --- |
| `--reviewer NAME` | Select only the named reviewers. Repeat once per reviewer. |
| `--scope repository` | Review the whole repository (default). |
| `--scope current_changes` | Review staged, unstaged and relevant untracked changes. |

The default reviewer names are `grug-review`, `skeptic-review`,
`aiken-drum-review`, `nasreddin-review` and `sisyphus-review`.
Use `productionization-review` to identify shared capabilities that could
benefit from a common interface. Use `emerging-patterns-review` to explore
recurring concepts and workflows. Findings marked `info` can describe
observations that need no corrective action.

## Run an interactive review server

Run the FastAPI experiment from this checkout. It starts with an empty report
and lets you run the bundled Codex reviewers from the page.

```bash
uv run --locked python hacks/interactive_review_fastapi.py
```

Open <http://127.0.0.1:8000/>. The server binds to loopback by default. Use
`--repo` to choose the repository to review and render source excerpts, and
`--theme system|light|dark` to select a theme.
The interactive report serves the pinned Datastar v1.0.4 runtime locally from
`hacks/static/`; its MIT license is included alongside the bundle.

The report also connects the existing Codex review experiment. Select Grug,
Skeptic, Aiken Drum, Nasreddin, Sisyphus, Productionization, Emerging Patterns,
or any combination,
enter a repository or directory path, and add optional review guidance in the
text area. Productionization looks across examples for shared capabilities that
may merit a coherent production interface. Then choose the whole repository or
current staged, unstaged, and relevant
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
shared `ReviewResult` contract in `hacks/review_contract.py` and report renderer
remain reusable: the live validated result replaces the page's navigation and
report through the same renderer used for a static report.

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

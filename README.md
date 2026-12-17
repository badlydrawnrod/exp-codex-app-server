# exp-codex-app-server

The installed `review` command runs read-only reviews. The `hacks/` directory
contains separate Python SDK and web experiments exploring
[composable tools](docs/architecture.md#composable-review-tools) and the
[Repo OS philosophy](docs/philosophy.md); those interfaces may change.

## Repository commands

Use Python 3.14 or newer and uv. From the repository root, install the locked
dependencies and run the production test suite. Production tests live in
`tests/`, use pytest and import only `exp_codex_app_server` APIs. They do not
depend on the experimental `hacks/` directory.

```bash
uv sync --locked
uv run --locked pytest tests/
```

The production test suite needs no Codex credentials. Experimental scripts and
tests under `hacks/` are separate from this canonical suite.
Codex reviews require a working local Codex setup. For contributor guidance,
start with [AGENTS.md](AGENTS.md).

## Review a repository

The installed `review` command can target any local Git checkout, including
one outside this project. From a checkout of this project, install the
package and run it with `uv`; `uvx` can also launch the packaged command
ephemerally:

```bash
uv run --locked review run /path/to/repository --reviewer grug --format markdown
uvx --from . review run /path/to/repository --reviewer grug
uvx --from exp-codex-app-server review run /path/to/repository --reviewer grug
review render review.json --format html
```

When running from this source checkout, `uvx --from .` tracks changes to
production Python files and bundled skill resources when refreshing its local
tool environment.

`run` writes JSON by default. Select `markdown` or `html` to write that report
instead. Progress and diagnostics go to stderr. Save JSON to render it later;
`review render - --format markdown` reads an artifact from stdin. A completed
review exits 0, while a partial or failed review emits its full selected
output and exits 1. Invalid requests and artifacts emit a stderr diagnostic
without a report. See the [accepted CLI contract](docs/specs/cli.md) for
scope, strategy, option and exit behavior.

### Try the experimental scripts

The CLI and web app call Grug, Skeptic and the other perspectives
“reviewers”. In the [architecture vocabulary](docs/architecture.md#review-vocabulary),
these are **review lenses**. One reviewer can apply several lenses.

### Try a review without Codex

After setup, check this project's `pyproject.toml` and display the result
as Markdown. Run both commands from the repository root. Choose a fresh
filename if you already have a `review.json`.

```bash
uv run --locked --offline python hacks/review_json.py --engine pyproject . > review.json
uv run --locked --offline python hacks/render_review.py --format markdown review.json
```

Expect **Valid TOML** and **No findings**. To try a different project,
replace `.` with its directory. A syntax error produces a finding. A missing
file stops the review, so check that the first command succeeded before
rendering. This check covers TOML syntax only.

### Review a repository with bundled skills

With Codex configured, run this from the project root. Replace
`/path/to/repository-to-review` with the directory you want Codex to inspect.
Choose a fresh output filename if you want to keep an existing `review.json`.

```bash
uv run --locked python hacks/review_json.py /path/to/repository-to-review > review.json
```

Progress and errors appear in the terminal. On success, open `review.json`
and look for `summary`, `reviewer_summaries` and `findings`. An empty
`findings` list is a valid result.

If you edit files while a review runs, findings may refer to an earlier
version. The tool does not lock the working tree or detect concurrent edits.

### Render a saved review offline

Use the single result from `review_json.py`. For a session,
[add `--session`](#filter-a-saved-session-by-severity). Once dependencies
are installed, neither command needs Codex, the reviewed repository or a
running server.
Choose fresh output filenames to avoid overwriting existing reports.

```bash
uv run --locked --offline python hacks/render_review.py --format markdown < review.json > review.md
uv run --locked --offline python hacks/render_review.py --format html review.json > review.html
```

Open `review.html` locally and select a finding to jump to it. Both reports
preserve attribution and any recorded evidence. **Unverified** means the
saved location lacks the identity needed to check the source. See
[saved reports](docs/specs/SPEC.md#saved-reports) for the source experiment
and input limits.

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
  --reviewer grug-review --reviewer skeptic-review > session.json
```

Use `--mode together` (the default) for one shared thread. Separate mode runs
one thread per reviewer concurrently with the same scope and guidance. The JSON
contains each run's status and result. Failures are included
in the output and produce a nonzero exit status, including for partial success.
Progress goes to stderr.

### Filter a saved session by severity

Use the `session.json` from the [thread comparison](#compare-shared-and-independent-reviewer-threads).
Even if one run failed, you can still inspect the others offline.

```bash
uv run --locked --offline python hacks/render_review.py --session --format markdown session.json
uv run --locked --offline python hacks/render_review.py --session --format html --severity medium session.json > medium.html
```

Check the session status first. In `medium.html`, each successful run shows
how many findings matched. Its summaries still describe the full run.
A failed run shows its error. Use `--severity` with either input shape to
select exactly `info`, `low`, `medium` or `high`. Omit it to see all findings.

### Reviewer and option reference

For `review_json.py`, `--engine` selects the reviewer. The default is
`codex`. The [offline reviewer](docs/specs/SPEC.md#substituting-a-reviewer)
uses `--engine pyproject` with its single `toml-syntax` lens. Add `--help`
after the engine name to list the available lenses and defaults.

With Codex, both [JSON runners](docs/specs/SPEC.md#review-output) use the
target repository as the working directory and load bundled skills. Use
`--guidance "..."` to supply context or priorities.

| Option | Effect |
| --- | --- |
| `--reviewer NAME` | Select a lens. Repeat once per lens. |
| `--scope repository` | Review the whole repository (default). |
| `--scope current_changes` | Review staged, unstaged and relevant untracked changes. |

The default Codex lenses are `grug-review`, `skeptic-review`,
`aiken-drum-review`, `nasreddin-review` and `sisyphus-review`.
Use `productionization-review` to identify shared capabilities that could
benefit from a common interface. Use `emerging-patterns-review` to explore
recurring concepts and workflows. Findings marked `info` can describe
observations that need no corrective action.

## Run an interactive review server

With Codex configured, start the local FastAPI server.

```bash
uv run --locked python hacks/interactive_review_fastapi.py
```

1. Open <http://127.0.0.1:8000/>. The report starts empty.
2. Enter an absolute path or one beginning with `~`. Select reviewers and
   choose the whole repository or current changes. Add guidance if useful.
3. Choose **Start review**. Watch elapsed time and the live activity trace.
   Long output is capped. Use **Cancel review** to stop the review.
4. After validation, inspect summaries, severity counts, attribution and
   highlighted excerpts. Aiken Drum findings include evidence, impact and
   confidence. Failures and cancellations clear the findings.

The server accepts one review at a time. Refreshing or disconnecting
interrupts it. Reconnecting opens an empty page. There is no saved history.
Use `--repo PATH` to set the initial directory and `--theme system|light|dark`
to choose a theme. The default binding is loopback.

### What this experiment demonstrates

FastAPI streams server-rendered updates over SSE. Datastar handles controls
and display state without custom browser JavaScript. The local copy of
Datastar v1.0.4 and its MIT licence are in [hacks/static/](hacks/static/).
See [architecture](docs/architecture.md#shared-review-path) for the rendering
and cleanup boundaries.

The [lifecycle tests](hacks/test_interactive_review_fastapi.py) simulate
events with a stub. They leave browser reconnection, live authentication,
multiple workers and remote use unverified.

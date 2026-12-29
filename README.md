# exp-codex-app-server

The installed `review` command runs read-only reviews and renders saved
sessions. [Run your first review](#review-a-repository). Production code lives in `src/exp_codex_app_server/`. Experiments
without a production equivalent remain in `hacks/`; they are in progress and
their interfaces may change.

## Repository commands

Use Python 3.14 or newer and uv. From the repository root, install the locked
dependencies and run the production test suite. Production tests live in
`tests/`, use pytest and import production package APIs only.

```bash
uv sync --locked
uv run --locked pytest tests/
```

Ruff is pinned in the development dependencies. Run it to apply safe lint
fixes, including import sorting, then check any remaining diagnostics:

```bash
uv run --locked ruff check
uv run --locked ruff check --no-fix
```

Unsafe fixes are disabled in the shared configuration. Ruff formatting is
available separately with `uv run --locked ruff format`; it is not part of the
lint-fix command.

The production test suite needs no Codex credentials. Tests for retained
experiments under `hacks/` are separate from this canonical suite. For
contributor guidance, start with [AGENTS.md](AGENTS.md).

## Review a repository

The installed `review` command can target any local Git checkout, including
one outside this project. Start with this complete workflow from the project
checkout. Listing reviewers and rendering saved files need no Codex credentials.
Running a review uses the bundled Codex runtime and requires Codex authentication
set up. Save the artifact outside the target checkout so it won't be part of
what you review.

```bash
# Discover available reviewers; this needs no target, credentials, or runner.
uv run --locked review reviewers

# Replace the target path with the repository to inspect, then save its session.
uv run --locked review run /path/to/repository --reviewer grug > review.json

# Render the saved artifact without invoking Codex or accessing the target.
uv run --locked review render review.json --format markdown
```

To discover registered runners and inspect their capabilities/options, use
`uv run --locked review runners` and
`uv run --locked review runners show codex`. Discovery is offline; it does not
probe runtime availability. See the [review discovery contract](docs/specs/review-discovery.md).

Alternatives: `run` writes JSON by default; use `--format markdown` or
`--format html` to write that report instead of JSON. Render HTML with
`uv run --locked review render review.json --format html`. To read an artifact
from stdin, use `uv run --locked review render - --format markdown`. You can
also launch the packaged command ephemerally with `uvx --from . review ...`
from this source checkout or `uvx --from exp-codex-app-server review ...`.
When running from this source checkout, `uvx --from .` tracks changes to
production Python files and bundled skill resources when refreshing its local
tool environment.

Progress and diagnostics go to stderr. A completed review exits 0, while a
partial or failed review emits its full selected output and exits 1. Invalid
requests and artifacts emit a stderr diagnostic without a report. See the
[accepted CLI contract](docs/specs/cli.md) for scope, strategy, option and
exit behavior.

## Experiments in progress

These experiments answer questions that the production CLI does not cover.
They are not supported production interfaces.

### Deterministic TOML reviewer

[`hacks/pyproject_reviewer.py`](hacks/pyproject_reviewer.py) checks TOML
syntax in a target's `pyproject.toml` without Codex. It produces a finding for
invalid syntax and a valid empty result for valid TOML. Its focused tests
exercise both outcomes and rejected inputs:

```bash
uv run --locked pytest hacks/test_pyproject_reviewer.py
```

### Direct SDK examples

[`hacks/explain_repo.py`](hacks/explain_repo.py),
[`hacks/explain_repo_async.py`](hacks/explain_repo_async.py), and
[`hacks/explain_repo_streaming_async.py`](hacks/explain_repo_streaming_async.py)
explore synchronous, asynchronous, and streaming SDK calls. Their `--help`
output describes each invocation. [`hacks/list_models.py`](hacks/list_models.py)
explores model listing, and
[`hacks/use_skills_pydantic_debug.py`](hacks/use_skills_pydantic_debug.py)
is a debugging sample.

### Finding selection and proposals

[`hacks/select_findings.py`](hacks/select_findings.py) writes a reusable
selection artifact, and [`hacks/propose_fixes.py`](hacks/propose_fixes.py)
turns selected findings and explicit source files into inspectable proposal
text. This pipeline does not apply patches. See
[`docs/architecture.md`](docs/architecture.md#shared-review-path) for its
boundary and supporting tests.

### Interactive FastAPI and Datastar app

The live app has no production equivalent. With Codex configured, start it
from the repository root:

```bash
uv run --locked python hacks/interactive_review_fastapi.py
```

Open <http://127.0.0.1:8000/>. Choose a repository and reviewers, then start
or cancel a review. The app streams server-rendered updates over SSE. Its
vendored Datastar v1.0.4 asset and licence are in [`hacks/static/`](hacks/static/).
Lifecycle tests use a stub operation; live Codex and browser reconnection
remain unverified. See the
[historical experiment record](FASTAPI_DATASTAR_EXPERIMENT_PLAN.md).

# Architecture

## Composable review tools

**Accepted direction.** Run a review once and decide later how to use it.
A reviewer can produce findings without knowing who will consume them.
A consumer can interpret them without knowing how to run the reviewer.
See the [Repo OS philosophy](philosophy.md) and [current behaviour](specs/SPEC.md).

Build a small Python library with a provider-independent core. Construct a
self-describing, versioned review session for every run, even a single run.
Write JSON by default; when requested, render Markdown or standalone HTML
directly from that session. Preserve the request, reviewer, run outcomes and
known source evidence. Keep a successful `ReviewResult` available for explicit
extraction; extracting it loses the request and failures in other runs.

**Architectural test.** Can a person or program with only the saved review
tell what was requested, what was examined, what was observed and what
remains uncertain?

The [two JSON commands](specs/SPEC.md#review-output) still have distinct
outputs and do not produce the richer session. The immediate direction is an
end-to-end path that records request and outcomes, then emits JSON or renders
a report directly. Saved JSON can be consumed independently later. The format
and migration remain open.

## Review vocabulary

**Working vocabulary.** Use these distinctions in design discussions.
The names are provisional. Only some have corresponding Python types today.

| Term | Meaning |
| --- | --- |
| Review lens (`ReviewLens`) | A perspective on what to look for. Grug looks for unnecessary complexity. Skeptic challenges assumptions. A bundled skill supplies instructions for a lens. |
| Reviewer | The capability that performs a review. A Codex-backed reviewer can apply several lenses in one run. |
| Review request | The target, scope, selected lenses and guidance for a review. |
| Review run | One attempt to perform a review. It may succeed, fail or be cancelled. |
| Review session | The original request and its runs, including their outcomes and known source identities. A session can partially succeed. |
| Review result (`ReviewResult`) | The validated summary, per-lens summaries and attributed findings from a successful review. Zero findings is a valid result. |
| Finding | An observation with attribution, locations and any supporting evidence. |
| Review selection | A subset of findings that retains the selection criteria and enough context to explain coverage and omissions. |
| Review event | A notification about the work in progress. Tool commands and output deltas are implementation diagnostics. |
| Observer | Receives live events, for example to display progress. |
| Renderer | Presents a result as a report or view. |
| Transformer | Derives data from review results. A filter can select findings while retaining the original run and its outcome. |

**Two lenses can share a run.** In the [thread experiment](../hacks/review_threads_json.py),
Grug and Skeptic share one Codex thread in `together` mode. In `separate`
mode each gets its own thread and can fail independently. Today's
`--reviewer`, `reviewers` and `reviewer_summaries` refer to
lenses. Keep that mapping in mind when reading existing code and saved JSON.

## Agreed boundaries

These are design goals. The [current experiments](#shared-review-path)
implement parts of them. The core owns the domain model and the contracts
on both sides of a review.

- **Driving API.** CLI, web and Python callers choose a reviewer and invoke
  shared operations. The core runs one review or groups runs into a session
  and accounts for their outcomes. Grouping currently lives in the
  [session CLI](../hacks/review_threads_json.py).
- **Driven API.** The core calls a reviewer through an async callable.
  Each reviewer owns its lens catalogue and rejects unsupported requests.
  The Codex adapter owns skill discovery and turn handling. Its optional
  diagnostics stay outside the shared progress contract.
- **Observation.** Callers own asyncio tasks and can cancel them. Reviewers
  own cleanup. An optional callback supplies display messages. The task
  supplies the outcome independently of any transcript.
- **Interchange.** Use typed values inside the library and versioned JSON
  between programs. Keep progress off stdout. Separate the reviewer
  response schema from the format we save. The reviewer supplies
  observations. The application records the request and execution facts
  it can establish, including which reviewer ran.
- **Selection.** Let tools select findings independently of rendering.
  Preserve criteria, run boundaries, attribution, failures and original counts.
  References must trace findings and evidence back to their run. A finding
  can inform an inspectable proposal; it never authorises an edit.
- **Presentation.** Markdown, standalone HTML and interactive views share
  selection and evidence rules. Compose full HTML pages and individual
  fragments from shared rendering functions. Keep FastAPI, Datastar and
  live connection state in the web layer.

## Making components predictable

Promote proven components from `hacks/` into the library by responsibility.
Keep model, operations, selection, source resolution and interchange easy
to find. Group reviewer adapters, presentation, CLI and web code separately.
Let concrete examples settle names and layout before moving files.

Protect these boundaries with [mechanical checks](engineering.md#enforce-agreed-conventions-mechanically).
Check that the core cannot import adapters or presentation, that offline
consumers work without Codex or web imports, and that reviewers and
renderers pass shared contract examples. Keep saved fixtures for round-trip
and compatibility checks as the format evolves.

## Open questions and experiments

The experiments support the boundaries above; their artefacts and identifiers
are prototypes. Open questions include the JSON format and compatibility
policy, durable finding identity, source capture and snapshot retrieval,
cancellation in saved sessions, and how to generate and assess concrete changes.

## Shared review path

These are the current experiments. Earlier standalone examples can have
their own models, prompts and execution paths.

| To change | Start here |
| --- | --- |
| Data and generated schema | [review_contract.py](../src/exp_codex_app_server/review_contract.py) defines SDK-independent Pydantic models. |
| Run one review | [review_operation.py](../src/exp_codex_app_server/review_operation.py) prepares a `ReviewRequest` and calls the supplied `Reviewer`. The core imports neither Codex nor web code. |
| Deterministic review | [pyproject_reviewer.py](../hacks/pyproject_reviewer.py) checks TOML syntax with the standard library. See [how to run it](../README.md#try-a-review-without-codex). |
| Bundled lenses and Codex execution | [codex_reviewer.py](../hacks/codex_reviewer.py) owns the lens catalogue, prompt, read-only turn, diagnostics and response validation. [skill_discovery.py](../hacks/skill_discovery.py) checks enabled names and exact paths. See [skill locations](skills.md#runtime-reviewers). |
| Session outcomes | [review_session.py](../src/exp_codex_app_server/review_session.py) validates the session and individual run outcomes. |
| Saved intent and sources | [review_artifact.py](../hacks/review_artifact.py) prototypes a session with declared intent and run-scoped captures. The review commands do not yet produce it. |
| Independent selection | [select_findings.py](../hacks/select_findings.py) prototypes a selection; [propose_fixes.py](../hacks/propose_fixes.py) consumes it and restates recommendations without generating patches. |
| CLI output | The [proposed CLI contract](specs/cli.md) separates review JSON from offline rendering. [Compare both current runners](specs/SPEC.md#review-output) before choosing a parser. |
| Offline reports | [render_review.py](../hacks/render_review.py) validates one result or session. [report_view.py](../src/exp_codex_app_server/report_view.py) selects findings for [Markdown](../src/exp_codex_app_server/markdown_report.py) or [HTML](../src/exp_codex_app_server/html_report.py). For a single result both accept a [source resolver](../src/exp_codex_app_server/review_source.py). |
| HTML for live reviews | [use_skills_html_highlighted.py](../hacks/use_skills_html_highlighted.py) renders reports and also has a separate runner. Excerpts read the current checkout, which may differ from the reviewed revision. |
| Web sessions and cancellation | [interactive_review_fastapi.py](../hacks/interactive_review_fastapi.py) owns the task, queue, cleanup and Datastar patches. See [lifecycle tests](../hacks/test_interactive_review_fastapi.py). |

The web experiment shares session HTML rendering between saved views and
live completion. Its live shell owns controls and connection state. Check
static output and live navigation when changing either. Some terminal-state
fragments still use HTML markers. A client can disconnect before the first
activity event, so cleanup must cover initial patches too. The
[completed experiment](../FASTAPI_DATASTAR_EXPERIMENT_PLAN.md) records the
original scope and evidence.

### Running one review

The [single-result CLI](../hacks/review_json.py) selects a reviewer and its
available and default lenses. It passes the reviewer, target directory,
lens names, scope and guidance to `run_review`. Each reviewer checks which
requests it supports. For example, the TOML reviewer cannot interpret
free-text guidance.

The experimental reviewer callable takes a request and an async activity
callback. The operation supplies a no-op when the caller only wants a
result. CLI logs and web status panels use the same messages. The web
trace also uses Codex tool details and output deltas, so it subscribes
directly to the adapter for those diagnostics.

The caller owns the asyncio task. The reviewer owns cleanup. Only the
Codex adapter knows when it has a turn to interrupt. The task's outcome
supplies success, failure or cancellation, even if the reviewer never
started. See [observation and cancellation](specs/SPEC.md#observing-and-cancelling-a-review).

### Keeping coverage when filtering

A `ReviewResult` records what a successful run reported. A `SessionResult`
also records which lenses were requested together and which runs failed.
A completed run says the reviewer returned a valid result. It cannot prove
that every requested lens contributed. Keep the requested lens IDs and
the reviewer’s actual attribution visible separately.

The [offline reports](specs/SPEC.md#saved-reports) select findings within
each run. They keep failures visible and label summaries of the full run.
Distinguish an empty success, no filter matches and an incomplete review.
Two runs may describe the same problem with different evidence or locations.
Keep both observations until we know how to establish equivalence. A source
capture for one run cannot verify another run's locations.

### Identifying the reviewed source

Keep three questions separate. A location says where to look. Source
identity says which bytes were examined. Evidence records what supports
the observation. Establish identity during the run when possible. Mark it
unverified when unknown. A comparison side (`base` or `head`) can refer to
either a pinned snapshot or a transient file. A digest checks supplied bytes;
it cannot recover them or prove what the reviewer read. A saved excerpt can
preserve evidence when source bytes are unavailable. Scope captures to their
run so another run cannot silently supply evidence.

**Single-user assumption.** The user accepts the consequences of changing
files during a review. For a finding known to refer to the working file,
we could capture its fingerprint and lines when the finding becomes
available, before returning the result. That relies on the file staying
unchanged during the run. It cannot establish what Codex read.

Even in an untouched checkout, the Git index and working file can differ.
A pinned reference identifies the source only when the review used that
snapshot. The current request supplies a directory and scope, and the
result supplies coordinates. Neither binds a finding to a particular
version. See [how saved reports handle this](specs/SPEC.md#saved-reports).

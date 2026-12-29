# Architecture

## Composable review tools

**Accepted direction.** Run a review once and decide later how to use it.
A review runner can produce findings without knowing who will consume them.
A consumer can interpret them without knowing how to invoke the runner.
See the [Repo OS philosophy](philosophy.md) and [current behaviour](specs/SPEC.md).

Build a small Python library with a provider-independent core. Construct a
self-describing, versioned review session for every run, even a single run.
Write JSON by default; when requested, render Markdown or standalone HTML
directly from that session. Preserve the request, reviewers, runner
assignments, run outcomes and known source evidence. Keep a successful
`ReviewResult` available for explicit extraction; extracting it loses the
request and failures in other runs.

**Architectural test.** Can a person or program with only the saved review
tell what was requested, what was examined, what was observed and what
remains uncertain?

The production [CLI](specs/cli.md) records requests and outcomes in a
versioned session, then emits JSON or renders a report directly. Saved JSON
can be consumed independently later. The CLI contract defines the artifact
envelope and major-version compatibility policy. Future cross-version
migration remains open.

### Command boundaries

Commands compose through saved artifacts. A stage can run now or later, on
another machine, without the process or UI that produced its input. Keeping
commands under `review` makes them easy to find; it does not require a shared
runtime between invocations.

| Command | Status | Input | Output | Side effects and limits |
| --- | --- | --- | --- | --- |
| `review run` | [Shipped](specs/cli.md#run-once-use-later) | Explicit target checkout and review request | Versioned session JSON by default; Markdown or HTML if requested | Reads the target and invokes review runners without editing the target's working files. Some scopes can update Git metadata. |
| `review render` | [Shipped](specs/cli.md#run-once-use-later) | Saved session JSON from a file or stdin | Markdown or standalone HTML | No runner, source checkout or network required. |
| `review triage` | [Proposed](specs/triage.md) | Saved session; optionally earlier decisions to resume | Standalone HTML editor, or [tentative inline terminal editor](specs/triage-editor.md); both can export the same decision JSON | Records intent only. Does not invoke a runner or edit a checkout. |
| `review fix` | Future; no accepted command contract | Candidate: saved session, decisions and explicit target | Candidate: a plan or patch and verification results | Authorization, source revalidation and permission to write must be specified separately. A finding never authorizes an edit. |

For example, keep `review.json` outside the checkout. Even after that checkout
has been removed, the saved evidence is enough to render a report:

```sh
review render - --format markdown < review.json > review.md
```

This boundary is exercised in [`tests/test_review_cli.py`](../tests/test_review_cli.py).
When adding a stage, ask whether a different producer could supply the same
artifact without changing the consumer. Keep the format and validation shared;
keep presentation and side effects behind their own interfaces.

## Review vocabulary

**Working vocabulary.** Use these distinctions in design discussions.
The names are provisional. Only some have corresponding Python types today.

| Term | Meaning |
| --- | --- |
| Reviewer | A review definition that specifies what to examine, how to examine it, and which scope and input kinds it can assess. Examples include Grug, Skeptic, a TOML check, or the `bugprone` check. |
| Review runner | The mechanism that executes reviewers. Examples include Codex and `clang-tidy`. A runner declares compatible reviewers, the scope inputs it can provide, supported strategies and a default strategy. |
| Review strategy | Determines how reviewers assigned to one runner are grouped and applied, for example independently, sequentially or together. |
| Review scope | The part of a target to examine, such as the whole repository, selected paths, local changes, committed branch changes, a base/head comparison or a pull request. |
| Review request | The target, scope, selected reviewers, runner choices or resolution policy, per-runner strategies and guidance. |
| Review run | One execution attempt by a review runner for one or more reviewers. It may succeed, fail or be cancelled. |
| Review result (`ReviewResult`) | The validated outcome of a successful review run that assessed applicable input, including summaries and findings attributed to reviewers. Zero findings is a valid result. |
| Reviewer coverage | Whether each requested reviewer assessed applicable input, had no applicable input, failed or was not attempted. |
| Review session | The original request and its runs, reviewer coverage and known source identities. A session can partially succeed. |
| Finding | An observation with attribution, locations and any supporting evidence. |
| Review selection | A subset of findings that retains the selection criteria and enough context to explain coverage and omissions. |
| Review event | A notification about the work in progress. Tool commands and output deltas are implementation diagnostics. |
| Observer | Receives live events, for example to display progress. |
| Renderer | Presents a result as a report or view. |
| Transformer | Derives data from review results. A filter can select findings while retaining the original run and its outcome. |

**Reviewers can share a run.** The installed CLI uses `--reviewer` for review
definitions and `--runner` for the execution mechanism. A qualified selector
such as `clang-tidy:bugprone` binds a runner to a reviewer.

## Agreed boundaries

These are design goals. The [current experiments](#shared-review-path)
implement parts of them. The core owns the domain model and the contracts
on both sides of a review.

- **Driving API.** CLI, web and Python callers choose reviewers, resolve
  compatible runners, validate scope support, identify applicable reviewer
  inputs, group applicable reviewers by runner and apply a strategy to each
  group through shared operations. The CLI is primarily for reviewing a
  caller-selected local checkout, which may be separate from where the CLI
  package is installed or invoked. The target is explicit request data; the
  core does not infer it from the package location. The core runs one review
  or groups runs into a session and accounts for their outcomes.
  [orchestrate.py](../src/exp_codex_app_server/orchestrate.py) executes the
  preflighted groups, preserves request order and records per-reviewer
  coverage. Committed-head reviews use a temporary detached Git worktree,
  while working-tree scopes read the caller's checkout directly.
- **Driven API.** The core calls a review runner through an async callable.
  Each runner declares which reviewers and scope inputs it can execute, which
  strategies it supports and its default strategy, and whether it can reuse a
  shared execution context. Each reviewer declares
  which scope and input kinds it can assess. Reject known unsupported
  reviewer/runner/scope combinations before starting runs. A reviewer may
  require a runner; otherwise runner resolution can use the configured default
  if it is compatible. A qualified reviewer selector can bind a specific runner.
  The Codex runner owns skill discovery and turn handling. Bundled reviewer
  definitions and skill files are package resources discovered from the
  installed CLI package, never from the target repository; the target is review
  input, not a source of CLI reviewers. Any future external skill source must
  be explicit and recorded. Optional diagnostics stay outside the shared
  progress contract.
- **Observation.** Callers own asyncio tasks and can cancel them. Runners
  own cleanup and may emit activity messages. Orchestration can report
  run-scoped starts, activity and outcomes to an optional observer. The task
  supplies the outcome independently of any transcript.
- **Interchange.** Use typed values inside the library and versioned JSON
  between programs. Keep progress off stdout. Separate the reviewer
  definitions and runner output schema from the format we save. The runner
  supplies observations. The application records the request and execution
  facts it can establish, including the requested scope and its resolved
  source references, per-reviewer coverage, which reviewers ran and which
  runner executed them.
- **Selection.** Let tools select findings independently of rendering.
  Preserve criteria, run boundaries, attribution, failures and original counts.
  References must trace findings and evidence back to their run. A finding
  can inform an inspectable proposal; it never authorises an edit.
- **Presentation.** Markdown, standalone HTML and interactive views share
  selection and evidence rules. Compose full HTML pages and individual
  fragments from shared rendering functions. Keep FastAPI, Datastar and
  live connection state in the web layer.

## Making components predictable

Treat `hacks/` as disposable experiments, not as part of the production
package. Experiments can provide evidence and guide design, but production
code, tests, package builds and documented production commands must not depend
on files in `hacks/`. The directory may be removed without breaking the
library, CLI or production test suite. When an experiment proves a capability,
implement or move it into the library by responsibility and update its callers.
Keep model, operations, selection, source resolution and interchange easy to
find. Group runner adapters, presentation, CLI and web code separately. Let
concrete examples inform names and layout without making their location a
production dependency.

Protect these boundaries with [mechanical checks](engineering.md#enforce-agreed-conventions-mechanically).
Check that the core cannot import adapters or presentation, that offline
consumers work without Codex or web imports, and that runners and renderers
pass shared contract examples. Keep saved fixtures for round-trip
and compatibility checks as the format evolves.

## Open questions and experiments

The experiments support the boundaries above; their artefacts and identifiers
are prototypes. The accepted CLI contract now defines the first JSON schema
version and compatibility policy, and selects GitHub through the target's
`origin` remote for pull-request and default-branch resolution. Remaining open
questions include durable finding identity, source snapshot retrieval,
cancellation in saved sessions, and how to generate and assess concrete
changes. See the [CLI contract](specs/cli.md) for its selected distribution,
executable and GitHub resolution behavior.

## Shared review path

The installed CLI uses the shared production path below. Rows that point into
`hacks/` describe separate experiments; they do not define the production
command contract.

| To change | Start here |
| --- | --- |
| Data and generated schema | [review_contract.py](../src/exp_codex_app_server/review_contract.py) defines SDK-independent result, request, scope, source, reviewer and runner capability models. |
| Request preflight | [preflight.py](../src/exp_codex_app_server/preflight.py) resolves reviewer/runner choices, capability support, strategies, option routing and applicability before execution. The [runner definitions](../src/exp_codex_app_server/runners/definitions.py) declare the bundled Codex capabilities; applicability checks are supplied by the caller because input matching belongs to each review definition. |
| Session orchestration | [orchestrate.py](../src/exp_codex_app_server/orchestrate.py) executes applicable groups using independent, sequential or joint strategy semantics. It passes the resolved scope and selected-head checkout to each runner and validates outcomes into a `ReviewSession`. |
| Target and Git scope resolution | [scope_resolution.py](../src/exp_codex_app_server/scope_resolution.py) resolves caller-relative repository targets, validates target-contained paths, and produces Git diffs and source references. Its provider interface keeps metadata lookup injectable; the initial [GitHub adapter](../src/exp_codex_app_server/providers/github.py) uses the target's `origin` and authenticated `gh` CLI. Fetching selected commits may update Git metadata, but does not switch branches or change working files. |
| Session outcomes | [review_session.py](../src/exp_codex_app_server/review_session.py) defines the versioned `ReviewSession`, per-reviewer applicability and coverage, and validated run outcomes. `SessionResult` remains the smaller renderer input used by the existing report path. |
| Saved session evidence | [review_artifact.py](../src/exp_codex_app_server/review_artifact.py) captures bounded source excerpts into finding locations during the run and validates versioned JSON without later filesystem access. Committed sides use their resolved revision in a temporary worktree; working-tree sides use only the selected checkout. |
| Run one review | [review_operation.py](../src/exp_codex_app_server/review_operation.py) prepares a runner-specific `RunnerReviewRequest` and calls the supplied runner. It carries the resolved scope, routed options and execution-context ID. The core imports neither Codex nor web code. |
| Deterministic review | [pyproject_reviewer.py](../hacks/pyproject_reviewer.py) currently combines the TOML check with its execution. See [how to run it](../README.md#deterministic-toml-reviewer). |
| Bundled review definitions and Codex execution | The production [Codex runner](../src/exp_codex_app_server/runners/codex.py) owns the reviewer registry, prompt, read-only Codex turn, diagnostics and response validation. Its [skill resolver](../src/exp_codex_app_server/runners/skills.py) loads package resources from `runners/reviewer_skills/`. See [skill locations](skills.md#runtime-reviewers). |
| Saved intent and sources | [review_artifact.py](../src/exp_codex_app_server/review_artifact.py) captures run-scoped excerpts and reads/writes the versioned `ReviewSession` artifact. The installed CLI uses this boundary for JSON and offline rendering. |
| Independent selection | [select_findings.py](../hacks/select_findings.py) prototypes a selection; [propose_fixes.py](../hacks/propose_fixes.py) consumes it and restates recommendations without generating patches. |
| CLI output | [cli.py](../src/exp_codex_app_server/cli.py) implements the accepted [`review run` and `review render` contract](specs/cli.md). It coordinates shared resolution, preflight, orchestration, evidence capture and rendering; Codex is imported only for an applicable run. |
| Offline reports | [report_view.py](../src/exp_codex_app_server/report_view.py) selects findings for [Markdown](../src/exp_codex_app_server/markdown_report.py) or [HTML](../src/exp_codex_app_server/html_report.py) from versioned sessions and supported result inputs. Saved sessions render only embedded source context; HTML is standalone and uses embedded Pygments CSS. |
| Direct SDK examples | The [examples in progress](../README.md#direct-sdk-examples) explore SDK calls outside the installed review workflow. |
| Web sessions and cancellation | [interactive_review_fastapi.py](../hacks/interactive_review_fastapi.py) owns the task, queue, cleanup and Datastar patches; [interactive_report.py](../hacks/interactive_report.py) renders its live shell. See [lifecycle tests](../hacks/test_interactive_review_fastapi.py). |

The web experiment shares session HTML rendering between saved views and
live completion. Its live shell owns controls and connection state. Check
static output and live navigation when changing either. Some terminal-state
fragments still use HTML markers. A client can disconnect before the first
activity event, so cleanup must cover initial patches too. The
[completed experiment](../FASTAPI_DATASTAR_EXPERIMENT_PLAN.md) records the
original scope and evidence.

### Running one review

The installed [CLI](../src/exp_codex_app_server/cli.py) maps `review run` and
`review render` arguments into the shared production contracts and operations.
The accepted [CLI contract](specs/cli.md) uses `--runner` for execution
mechanisms and repeatable `--reviewer` options for review definitions.

The caller owns the asyncio task. The runner owns cleanup. Only the
Codex adapter knows when it has a turn to interrupt. The task's outcome
supplies success, failure or cancellation, even if the reviewer never
started. The retained [interactive app](../README.md#interactive-fastapi-and-datastar-app)
explores how to present that lifecycle in a web session.

### Keeping coverage when filtering

A `ReviewResult` records the result of a successful run. A `SessionResult`
also records which reviewers were requested for each run and which runs
failed. A completed run says the runner returned a valid result. It cannot
prove that every requested reviewer contributed. Keep the requested reviewer
IDs and the runner's actual attribution visible separately. The in-progress [selection and proposal experiments](../README.md#finding-selection-and-proposals)
explore reusable selection context and inspectable recommendations.

Distinguish a reviewer that assessed applicable input and found nothing from a
supported reviewer with no applicable input. The first is a successful empty
result; the second is recorded as not applicable in per-reviewer session
coverage and is not a runner failure. This coverage is needed for joint runs,
where some requested reviewers may apply while others do not. Execute the
applicable reviewers together and keep the others visible in the session.

The [offline reports](specs/cli.md#filtering-and-outcomes) select findings within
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
it cannot recover them or prove what the runner read. A saved excerpt can
preserve evidence when source bytes are unavailable. Scope captures to their
run so another run cannot silently supply evidence.

The selected diff defines which changes a review should assess. A runner may
inspect the full target tree at the scope's selected head source for context; a
path filter narrows which changes findings should address, not which files can
provide context. Findings may cite unchanged code or another file when it
explains an issue caused by a scoped change. Keep the selected base and head
source identities with the run so findings and excerpts can be interpreted
against the right sources.

**Single-user assumption.** A review does not lock or snapshot a working tree.
The user accepts that files may change while a runner reads them and that a
finding can be stale by the time the review finishes. This is like reading a
file and then editing it while its earlier contents remain visible in a
terminal. Captured excerpts preserve useful context but may not be the exact
bytes a runner read. Record source identity when known and mark it unknown when
the relationship cannot be established; do not make review success depend on
the working tree remaining unchanged.

Even in an untouched checkout, the Git index and working file can differ.
A pinned reference identifies the source only when the review used that
snapshot. The production session records resolved sources and captured
context when available. Coordinates alone cannot establish which bytes the
runner read. See [source capture](specs/cli.md#capturing-and-rendering-excerpts).

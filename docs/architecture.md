# Architecture

## Composable review tools

**Accepted direction, 11 December 2026.** Run a review once and decide later how to use it.
A reviewer can produce findings without knowing who will consume them.
A consumer can interpret them without knowing how to run the reviewer.
See the [Repo OS philosophy](philosophy.md) and [current behaviour](specs/SPEC.md).

## Review vocabulary

**Working vocabulary.** Use these distinctions in design discussions.
The names are provisional. Only some have corresponding Python types today.

| Term | Meaning |
| --- | --- |
| Review lens (`ReviewLens`) | A perspective on what to look for. Grug looks for unnecessary complexity. Skeptic challenges assumptions. A bundled skill supplies instructions for a lens. |
| Reviewer | The capability that performs a review. A Codex-backed reviewer can apply several lenses in one run. |
| Review request | The target, scope, selected lenses and guidance for a review. |
| Review run | One attempt to perform a review. It may succeed, fail or be cancelled. A session groups runs and can partially succeed. |
| Review result (`ReviewResult`) | The validated summary, per-lens summaries and attributed findings from a successful review. Zero findings is a valid result. |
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

- **Driving API.** CLI, web and Python callers ask the same review operation
  to run or cancel work. The operation coordinates grouping, progress,
  completion and failure.
- **Driven API.** The core calls a reviewer to perform the work. An adapter
  translates between the core contract and a provider such as Codex. Only
  the adapter needs to understand how to interrupt a Codex turn.
- **Notifications.** Observers can present live progress. Callers can obtain
  the outcome without subscribing to events or parsing a transcript.
- **Interchange.** Use typed Python values internally and versioned JSON
  between processes. A JSON round trip should preserve the result. Keep
  progress off machine-readable stdout.
- **Presentation.** Render saved results as Markdown, navigable standalone
  HTML or interactive views without invoking Codex. Keep FastAPI and Datastar
  in the web presentation layer.
- **Further use.** Filters and mergers preserve attribution. A finding can
  inform an assessment or proposed change. It never authorises an edit.

## Open questions and experiments

| Question | Experiment that could answer it |
| --- | --- |
| What must travel with a review? | Render the same saved JSON as Markdown and HTML after the checkout changes. Check which excerpts or revision details are needed to avoid misleading readers. |
| Where does provider knowledge leak out? | Substitute a deterministic reviewer for Codex. Try completion and cancellation with and without an observer. Check whether callers need provider-specific types. |
| What must a session preserve? | Fail one of two independent runs. Try filtering and combining the remaining findings without losing attribution or implying complete coverage. |

Use the evidence to settle API signatures, event and error shapes, JSON
versioning and compatibility, command names and package layout. These
experiments are proposals. See the [specs](specs/SPEC.md) for what callers
can rely on today.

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
| CLI output | [Compare both runners](specs/SPEC.md#review-output) before choosing a parser. |
| Offline reports | [render_review.py](../hacks/render_review.py) validates one result or session. [report_view.py](../src/exp_codex_app_server/report_view.py) selects findings for [Markdown](../src/exp_codex_app_server/markdown_report.py) or [HTML](../src/exp_codex_app_server/html_report.py). For a single result both accept a [source resolver](../src/exp_codex_app_server/review_source.py). |
| HTML for live reviews | [use_skills_html_highlighted.py](../hacks/use_skills_html_highlighted.py) renders reports and also has a separate runner. Excerpts read the current checkout, which may differ from the reviewed revision. |
| Web sessions and cancellation | [interactive_review_fastapi.py](../hacks/interactive_review_fastapi.py) owns the task, queue, cleanup and Datastar patches. See [lifecycle tests](../hacks/test_interactive_review_fastapi.py). |

When editing the live renderer, check both static output and live navigation. The server
extracts fragments using HTML markers. A client can disconnect before the
first activity event, so cleanup must cover initial patches too. The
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
Two runs may describe the same problem with different evidence or locations.
Keep both observations until we know how to establish equivalence. A source
capture for one run cannot verify another run's locations.

### Identifying the reviewed source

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

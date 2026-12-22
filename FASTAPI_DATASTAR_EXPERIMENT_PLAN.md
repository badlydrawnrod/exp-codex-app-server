# Experiment plan: Interactive reviews with FastAPI and Datastar

**Status:** Historical record. Stages 1–5 are complete; the interactive app
remains an experiment in progress because production has no equivalent.

## Repository fit

This checkout is `exp-codex-app-server`, a collection of small exploratory Python scripts rather than a supported application package. The examples live in `hacks/`; the packaged entry point under `src/` is not the destination for this experiment.

- Put the experiment's Python code in `hacks/` (a focused script such as `hacks/interactive_review_datastar.py` is the starting shape).
- Keep any minimal templates, static assets, sample review data, and focused tests under `hacks/` too, so the learning stays together with the other experiments.
- If new Python dependencies are needed, add only those needed to the root `pyproject.toml` and update `uv.lock` with `uv`.
- Add concise run instructions to the root `README.md` when documenting the finished experiment.
- Preserve the existing `hacks/` scripts; do not move the experiment into `src/` or reshape the repository around it.

The experiment began with prototype contract, HTML rendering and progress
scripts. Those supporting prototypes have since been retired as production
equivalents were added. The live app remains under `hacks/` and uses the
production review contracts and operations. The repository targets Python
3.14 or newer and manages dependencies with `uv`.

## Objective

Explore whether FastAPI and Datastar provide a simple, effective foundation for a locally hosted interactive code review application that can consume events from a coding agent. Optimize for learning and evidence from working software, not production architecture.

## Stages

### 1. Serve an existing review report

- [x] Read repository guidance and inspect the early highlighted-report prototype.
- [x] Serve a representative structured review result through FastAPI, without requiring a live Codex session.
- [x] Base the interface on the existing HTML report and reuse its rendering where practical.
- [x] Preserve review summaries, severity, reviewer attribution, finding navigation, source locations, syntax-highlighted excerpts, and readable presentation.
- [x] Use Datastar for severity filtering and finding selection without full page reloads.

### 2. Explore asynchronous updates

- [x] Add a small simulated or recorded review-event sequence; do not build a review engine.
- [x] Use Datastar SSE to update review status, elapsed time, agent activity, available controls, and results.
- [x] Demonstrate server-rendered HTML patches and reactive signals where appropriate.
- [x] Assess whether this avoids custom JavaScript and duplicated browser-side application state.

Stage 2 assessment: The lifecycle is a short server-side timeline streamed as Datastar
SSE. Signal patches update agent activity and mirror lifecycle values; HTML patches
render status, controls, and validated sample results. No custom browser JavaScript or
second browser-side application store was needed. The browser holds only Datastar's
reactive display signals; the server determines the sequence and rendered content.

### 3. Connect the existing Codex review experiment

- [x] Replace the simulated event source with the existing asynchronous Codex review implementation.
- [x] Support reviewer selection, review scopes already demonstrated by the experiments, starting a review, observing agent activity, viewing validated findings, and starting another review.
- [x] Investigate cancellation if the existing SDK supports it cleanly.
- [x] Preserve structured-output validation and reviewer attribution. Show findings only as validated domain objects, not incomplete streamed fragments.
- [x] Keep review operations independent of FastAPI, Datastar, and HTML presentation where practical. Treat Datastar events as presentation concerns.

Stage 3 assessment: The server now runs the existing bundled Grug and Skeptic
reviewers in a read-only Codex sandbox, with repository-wide and current-change
scope choices. The experiment's review runner receives activity and turn
callbacks; FastAPI translates activity and validated
domain results into Datastar SSE patches. The SDK exposes `AsyncTurnHandle.interrupt()`,
so a cancel control is implemented. Concurrent starts receive HTTP 409 while
one run is active. Structured output is validated as `ReviewResult` before any
findings are rendered. The real Codex run was not exercised as part of this
increment; failure, disconnect, refresh, reconnection, and cancellation behavior
remain for Stage 4. Completed reviews replace the full report document and
navigation through the shared renderer; failures and cancellations clear the
findings list and replace the document with a terminal message. The temporary
sample fixture was removed once the live review path was connected; the page
now starts with an empty report.
The elapsed counter is bound to a Datastar signal and receives a one-second
heartbeat independent of Codex activity events.

### 4. Investigate practical behavior

- [x] Exercise normal completion and review failure.
- [x] Exercise cancellation if implemented.
- [x] Check SSE disconnect cleanup and a fresh start after reconnect, and attempts to start concurrent reviews.
- [x] Check that finding navigation remains consistent as the interface updates.
- [x] Handle these cases predictably without unnecessary production infrastructure; add focused automated tests where useful.

Stage 4 assessment: Four focused async lifecycle tests use a stub review operation
to exercise completion, failure, cancellation, and an SSE client disconnect. A
disconnect interrupts the SDK turn when available, cancels the review task, and
releases the active-review lock, so refreshing or reconnecting starts from a
clean idle page and can start a fresh review. A concurrent start receives HTTP
409 while the first review remains active. The completion check verifies that
the same finding IDs appear in sidebar navigation and the rendered report, and
that severity counts match the validated findings. The disconnect test caught
and fixed cleanup not running when a client disconnected during the initial SSE
patches. These checks are app-level simulations: a live Codex run and an actual
browser refresh/reconnect were not exercised.

### 5. Record what was learned

- [x] Document how to run the experiment and what it demonstrates.
- [x] Record what worked well, what was unexpectedly difficult, and how much custom JavaScript was needed.
- [x] Explain how state is divided between browser and server, whether the review model and HTML rendering were reusable, and whether Datastar introduced undesirable coupling.
- [x] Record limitations and unverified assumptions.
- [x] Conclude with an evidence-based assessment of whether FastAPI and Datastar are worth taking forward.

Stage 5 assessment: The run instructions and findings are in the root README.
The experiment supports taking FastAPI and Datastar forward for local
prototypes: FastAPI wraps the existing async operation with a small HTTP/SSE
layer; Datastar handles status, controls, signals, and server-rendered patches
without custom browser JavaScript; and the validated `ReviewResult` plus shared
report renderer serve both static and live reports. The server owns the active
review lifecycle and validated result, while browser state is presentation
state. Datastar coupling is limited to the presentation boundary, although SSE
patch formatting and the pinned runtime would merit attention if the interface
grows.

The main lifecycle complication was disconnect cleanup, including disconnects
during initial SSE patches. Four focused tests use a stub operation to cover
completion, failure, cancellation, disconnect, concurrent start rejection, and
navigation/count consistency. The SDK's `AsyncTurnHandle.interrupt()` supports
the cancel and disconnect paths. These are app-level tests, not an actual
browser refresh/reconnect or live authenticated Codex run. The server is
single-process with one active review, no persisted history, and disconnect
abandons the run. This evidence supports further local experimentation, not a
claim of production readiness or multi-worker behavior.

## Constraints and working approach

- Follow existing repository guidance; use the existing Python toolchain and `uv`.
- Consult current official documentation and supported APIs. Use only freely available, open-source Datastar functionality.
- Bind to loopback by default and retain the existing read-only agent execution constraints.
- Preserve the existing experiments and their behavior.
- Avoid Node.js, frontend build tooling, additional JavaScript frameworks, databases, authentication frameworks, elaborate session management, speculative abstractions, and repository-wide refactoring.
- Implement and verify each stage as a small, observable increment. Reconsider the approach if complexity grows beyond what is needed to answer the experimental question.

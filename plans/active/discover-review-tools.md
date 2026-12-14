# Discover the review application incrementally

**Paused after experiment 9.** Wait for developer discussion before closing
the plan or starting further work.

## Objective

A developer can save a review once. Another person or program can inspect,
filter and present it later without Codex or the original conversation.
They can recover the original intent, assess coverage and trace a proposed
change back to the observation that prompted it.
A caller can change how the review runs without rewriting those consumers.
Readers can tell what source was reviewed. Never silently present different
code as evidence for a finding.

## Scope

Follow the [agreed boundaries and working vocabulary](../../docs/architecture.md).
Preserve the [two JSON outputs and interactive lifecycle](../../docs/specs/SPEC.md).
Keep reviews read-only. Leave unrelated experiments in `hacks/` alone.

These are proposed experiments. A failed hypothesis can answer a question.
An untested assumption leaves it open.
Follow the [specification rules](../../docs/engineering.md#specifications)
before introducing a lasting contract.

## Execution strategy

Use these starting assignments for this plan.

| Model | Reasoning | Responsibility |
| --- | --- | --- |
| GPT-6.3 Astra | High | Orchestrate the experiment, assess architectural trade-offs and independently verify the evidence. |
| GPT-6 Luna | High | Default for bounded implementation, investigation, tests and focused reviews. |
| GPT-6.1 Terra | Medium | Assist with integration, visual verification and tasks where Luna needs support. |

Give each agent a bounded task and an observable acceptance check. Run
independent tasks in parallel only within the current experiment. Use a
fresh context for independent reviews.

## Experimental checkpoints

Work on one numbered experiment at a time. At each checkpoint, the
orchestrator records the evidence below and reports to the developer.

- What did we expect, what happened and what surprised us?
- What changed, how did we verify it and what remains uncertain?
- What should we retain, revise or discard? How does that affect the
  architecture and the remaining experiments?

**Pause and wait for explicit developer approval before starting the next
experiment.** Record the decision and update the next action so a fresh
agent can tell where to resume.

## Evaluating the Repo OS

Can an agent complete a bounded task using the repository and the task
description alone? Record significant interventions, retries and rework
alongside the experiment's evidence. Consider whether the difficulty came
from the model, the assignment, the guidance or the architecture. Suggest
a change when the evidence supports it.

## Work

- [x] **1. Can the result stand alone?** Start with the shared
  [review contract](../../src/exp_codex_app_server/review_contract.py). Round-trip an empty
  review and a finding attributed to two lenses through JSON. Check nullable
  fields, locations and attribution. Reject malformed input and a session
  passed as a result. Repeat after moving the model into the existing
  [Python package](../../src/exp_codex_app_server/). Check that callers
  share one definition and that importing it needs no SDK or web imports.
  Record what the current shape can express before proposing schema changes.

  Compare a **pinned** location (an immutable commit or saved snapshot)
  with a **transient** location (a working file valid only while its content
  matches what was reviewed). Try a pinned base and transient head, then
  pin the same uncommitted head by saving a snapshot. Check that comparison
  side and stability vary independently. Try a whole-file hash to detect
  changes. A hash alone cannot recover missing source. Keep the encoding open.

- [x] **2. Can two consumers use the same saved review?** Render the same
  file as Markdown and navigable standalone HTML without starting Codex.
  Open the HTML offline and follow a finding link. Compare both reports
  with the fixture, including attribution and evidence. Separate the
  location (where), the saved excerpt (what was seen) and resolution
  (can we retrieve and verify the source now?). Test both reports against
  the same cases.

  | Change after review | Expected resolution |
  | --- | --- |
  | Leave the working file unchanged | Both locations resolve to their respective reviewed lines. |
  | Insert a line above the finding | The transient location is stale. The available pinned snapshot still resolves to the original lines. |
  | Delete the working file | The transient source is unavailable. An accessible snapshot still resolves. |
  | Make the pinned snapshot inaccessible while the working file exists | The pinned source is unavailable. Never substitute the working file. |

  Repeat with and without a saved excerpt. For stale or unavailable source,
  show the status and only display evidence captured at review time. Decide
  what needs to travel with the result before designing a versioned format.

- [x] **3. What must a caller know to run a review?** Trace one request from
  [the JSON CLI](../../hacks/review_json.py) through
  [the operation](../../src/exp_codex_app_server/review_operation.py). Separate the core's
  request and reviewer contract from Codex skill discovery, prompting and
  turn handling. Exercise a successful response and an invalid one with
  controlled inputs. Check that only validated results reach stdout and
  that failure remains distinguishable from zero findings. Record any
  provider details the caller still needs.

  **When can we reliably identify the source actually examined?** Change
  a working file during a controlled review. Compare the bytes read with
  the file at the start and end of the run. Try restoring the original
  before completion. Contrast this with reading a pinned snapshot. Record
  what the operation can verify, what only the reviewer knows and when a
  location must remain unverified. Leave the storage format open.

- [x] **4. Can a second reviewer replace Codex?** Supply a deterministic
  reviewer for the same operation. Run the same caller and renderers with
  each implementation. Compare behaviour on success and failure, without
  requiring identical findings. If switching requires a provider check in
  a consumer, revisit step 3. Keep the smallest interface both need.

- [x] **5. Can callers observe and cancel without knowing about turns?**
  Run a controlled review with and without a progress observer. Compare
  final results. Cancel before the first event and during work. Exercise
  disconnect and restart using the [web lifecycle tests](../../hacks/test_interactive_review_fastapi.py).
  Check cleanup, absence of a successful result on cancellation and that
  only the adapter interrupts Codex. Identify which events consumers need
  and which traces can stay provider-specific.

- [x] **6. Can we compose without losing meaning?** Use Grug and Skeptic
  together and separately in the [session runner](../../hacks/review_threads_json.py).
  Compare one shared run with two independent runs. Force one independent
  run to fail. Filter successful findings by severity and present them
  through the step 2 renderers. Check that a reader can tell who contributed,
  which run failed and whether a filter removed all findings. If a bare
  result loses coverage information, preserve session context and record
  the limitation before choosing a merge contract.

## Next experiments

Use the [revised architectural direction](../../docs/architecture.md#composable-review-tools)
to guide these checks. Keep new formats provisional. Reuse the same saved
examples across experiments so we can see where meaning is lost.

- [x] **7. Can a saved review preserve its intent?** Start with the
  [request](../../src/exp_codex_app_server/review_operation.py) and
  [session](../../src/exp_codex_app_server/review_session.py). Hold the
  findings constant while varying scope and guidance independently.
  Save a single run and a partially successful session. In a fresh process
  without Codex or the original checkout, recover the target, scope,
  guidance, requested lenses, reviewer, run grouping, reported attribution
  and failures. Check that missing attribution stays visible.

  Test [source identity](../../docs/architecture.md#identifying-the-reviewed-source)
  with a known working file, a different index version at the same path,
  a pinned snapshot and an unknown source. Repeat the step 2 change and
  deletion cases after saving and reloading. Check that no other run or
  checkout can silently supply evidence. Record which facts the application
  can establish, which need reviewer support and what older files lack.
  Decide what must travel before committing to a versioned format.

- [x] **8. Can an independent tool propose fixes from a selection?**
  Select findings by severity from a saved session. Pass the selection
  as JSON to a separate program that produces inspectable proposals.
  Give it no access to reviewer internals, report text or the conversation.
  Trace each proposal to its original run, finding and supporting evidence
  even when two findings have the same title or the display order changes.

  Compare empty success, zero matches, partial coverage and total failure.
  Change the target file and try missing evidence. Check that the consumer
  explains any uncertainty or reason it cannot propose a change. Verify
  the target stays unchanged. Record what identifiers and context the
  selection needs. Applying proposals and merging findings are out of scope.

- [x] **9. Can the web app use saved and live reviews alike?** Open a
  saved session in [FastAPI and Datastar](../../hacks/interactive_review_fastapi.py)
  without starting Codex. Feed the same data through a controlled live
  review. Compare both views with the offline reports for attribution,
  failures, counts, severity selection and source status. Exercise navigation
  in a browser, including partial coverage and zero matches.

  Try rendering the page and Datastar fragments from shared functions.
  Check that viewing saved data needs no live task and that cancellation,
  disconnect and restart still pass the [lifecycle checks](../../hacks/test_interactive_review_fastapi.py).
  Record what can be shared and what belongs to the live connection.

- [ ] Compare the outcomes with the objective and [close the plan](../README.md#maintain-and-close-the-plan).

## Evidence

Planning baseline at `fb62a08`. Inspection found an SDK-independent model,
a [renderer](../../hacks/use_skills_html_highlighted.py) that reads the
current checkout and a [web app](../../hacks/interactive_review_fastapi.py)
that interrupts turns directly.

For each step record the checked revision or local changes, inputs, checks,
observations, gaps and decision here. Start with the [local suite](../../AGENTS.md#check-a-change)
and add focused checks. Distinguish stub results from live Codex and browser
evidence.

### Step 1 — standalone result

**The result stands alone as data. It cannot identify the reviewed bytes.**
The [five contract tests](../../hacks/test_review_contract.py) passed against
both the original model at `486e4ac` and the local extraction. Empty and
two-lens results preserved attribution, nulls, paths, sides and line ranges.
Malformed input, a missing required nullable field and a session failed
validation.

The model moved unchanged into the package. The generated schema matched
before and after. All nine local tests passed. Both JSON commands retained
their output shapes with a stub reviewer. The operation, renderer and web
app imported the same class. An isolated Python process loaded the built
wheel and serialised a result with Codex, FastAPI, Uvicorn and Pygments
imports blocked. No live Codex or browser checks ran.

In a temporary Git repository, we committed a file, edited it and saved the
edited bytes with `git hash-object -w`. The transient and pinned heads had
identical location JSON. After deleting the file, the commit and saved blob
still yielded the respective bytes. Whole-file SHA-256 detected an insertion
above the finding and an unrelated append that left the line unchanged.
A digest can check available content but cannot recover it. A Git blob
also needs to be retained for future use.

**Recommendation.** Keep the extraction. Treat comparison side and source
stability independently. Leave the encoding open until the two consumers
show what evidence they need. Existing locations alone cannot verify excerpts.

**Delegation.** Luna High produced the fixtures and independently explored
source identity. A fresh Luna review identified gaps in nullable field
coverage. We added those cases and checked the complete round trip.

### Step 2 — independent consumers

The developer approved step 2 after step 1 was committed as `32d87ee`.
**One saved result was enough for both reports.** The [offline commands](../../README.md#render-a-saved-review-offline)
preserved findings, lens attribution and recorded evidence without a checkout.
Both marked bare coordinates unverified. No changes to the producers or
the JSON schema were needed.

- All 15 local tests passed with the step 2 changes. The [consumer tests](../../hacks/test_render_review.py)
  cover files, stdin, empty results, invalid input, sessions and escaping.
  The built wheel reproduced both reports with SDK and web imports blocked.
- The [source tests](../../hacks/test_report_sources.py) covered all four
  planned cases and a replaced snapshot, with and without saved excerpts.
  Both formats showed only the intended lines. Ambiguous captures supplied
  no code. These tests used separate in-memory captures and temporary files.
- In headless Firefox, a pointer click reached a visible `#finding-1` in
  both the plain and captured examples at 1280×800 and 390×844. The local
  files made no external requests. A separate Markdown parser check confirmed
  literal prose and fenced excerpts. No live Codex review ran.

**Recommendation.** Keep the renderers independent of source storage.
To recheck code later, bind each location to the reviewed content at review
time. A pinned source needs a retrievable snapshot reference. A working file
needs a fingerprint. To show code even after either source disappears, carry
the captured lines and their provenance. A later checkout cannot supply that
history. Leave storage, retention and the interchange format open.

**Delegation.** Luna High drafted the Markdown renderer and source matrix.
We simplified both after inspecting the output. Terra Medium verified the
offline navigation. A fresh Luna review prompted a parser check. Blockquotes
were already escaped, but numbered lists showed a stray backslash. Fixed
the escaping and added a regression check.

### Step 3 — reviewer boundary

The developer approved step 3 after step 2 was committed as `70e6bf9`.
**A caller can run a review without handling a turn or observing events.**
The CLI chooses the bundled lenses and [Codex reviewer](../../hacks/codex_reviewer.py).
The core checks the directory, scope and lens selection, then sends one
request. The adapter discovers skills, prompts Codex and validates its
response. The CLI still knows the adapter and its lens catalogue. Session
and web cancellation still need a turn handle.

- All 18 local tests passed with the step 3 changes. [Controlled SDK
  notifications](../../hacks/test_review_json.py) produced a two-lens result
  and an empty success. Malformed, incomplete, missing and commentary-only
  responses, failed or interrupted turns and a truncated stream all produced
  a nonzero exit and empty stdout. Previously the last message could count
  as a result without evidence of successful completion.
- A separate stub check exercised the session command on success and
  failure, web completion with trace events and a Python call without
  callbacks. The built wheel prepared a request and propagated failure
  with Codex and web imports blocked. No live Codex or browser checks ran.

**Source identity.** In a temporary Git repository, a controlled turn read
the working file, index or pinned commit at the same path. We also edited
the file during a turn, once leaving the change and once restoring it.
Restoration hid the changed read from start and end hashes. All five runs
returned the same fixture and both reports marked its locations unverified.
Only the controlled reader knew which bytes it used.

**Decision and recommendation.** The developer accepts edits during a
single-user review at their own risk. For a known working file, capture
at completion would suffice under [this assumption](../../docs/architecture.md#identifying-the-reviewed-source).
The index can still differ from that file. Keep the callable boundary
provisional and the saved format unchanged. Leave source selection and
capture open until a reviewer can identify what a finding refers to.

**Delegation.** Luna High reproduced the edit and restore case and drafted
the CLI tests. We simplified the stubs, used SDK notification types and
checked the remaining callers after a fresh Luna review flagged a gap in
session coverage.

### Step 4 — a second reviewer

The developer approved step 4 after step 3 was committed as `fe557e3`.
**The same operation and consumers worked unchanged.** The [single-result
CLI](../../hacks/review_json.py) selects either the Codex adapter or an
[async function](../../hacks/pyproject_reviewer.py) that checks the root
`pyproject.toml`. Only that selection needs to know how to construct the
reviewer and where to find its lens names and defaults.

- All 20 local tests passed. The [CLI tests](../../hacks/test_review_json.py)
  sent results with and without findings from both reviewers through JSON
  to Markdown and HTML. A syntax error produced an attributed finding.
  A failed Codex turn, missing file or unsupported request produced a
  nonzero exit and empty stdout.
- With Codex and web imports blocked, a fresh process produced identical
  JSON for implicit and explicit lens selection on a malformed CRLF file.
  The input stayed unchanged. A separate permission check denied read
  access and the command failed with a diagnostic. Both offline commands
  rendered all four saved results. Codex responses used controlled SDK
  events. No live Codex or browser checks ran.

**Recommendation.** Keep the callable. Substitution works for the result,
but capabilities differ. A syntax check cannot apply a Codex skill, follow
free-text guidance or review a diff. Reject unsupported requests explicitly.
Keep the lens catalogue with each reviewer. The experiment needs no shared
registry or new JSON fields. Observation and cancellation remain open.

**Delegation.** Luna High drafted the reviewer. Our instruction to skip
symlinks allowed an empty success for an unperformed check. We clarified
the failure case and added a regression test. A fresh Luna review identified
the missing permission check, which we ran in a temporary directory.

### Step 5 — observation and cancellation

The developer approved step 5 after step 4 was committed as `9fcb5c2`.
**Callers can use an ordinary asyncio task.** The [operation](../../src/exp_codex_app_server/review_operation.py)
accepts an optional activity callback. The CLI and web status panel need
only display messages. The task supplies the outcome. Only the Codex
adapter interrupts a turn. The web trace still opts into tool diagnostics.

- All 29 local tests passed. The [operation tests](../../hacks/test_review_operation.py)
  compared each reviewer's result with and without an observer. Cancellation
  before the first event skipped execution. During work it discarded even
  a valid answer received before completion. An interrupt failure still
  yielded cancellation. The session runner propagated cancellation. The
  offline TOML command's stdout still rendered as Markdown.
- Closing the event generator alone missed disconnects while sending
  headers or patches. The [web tests](../../hacks/test_interactive_review_fastapi.py)
  drove the streaming response through ASGI as well. A second start was
  rejected during cleanup and succeeded afterwards. A cancel request after
  completion could not replace the result.
- A temporary local process stood in for the app-server behind the installed
  SDK. We stubbed skill discovery and thread creation. Cancelling during
  launch or initialisation initially left the process running. After the
  adapter change, the process exited in both cases, during turn startup,
  during streaming and when it ignored the interrupt. The adapter allows
  two seconds for a late launch or an interrupt reply. This is best effort.
  No live Codex or browser check ran.

**Recommendation.** Keep task cancellation and the [optional callback](../../docs/specs/SPEC.md#observing-and-cancelling-a-review).
The callback is awaited, so a failing observer can fail a run. Cancellation
is cooperative and cannot pre-empt synchronous TOML parsing. Keep tool
output and command details out of the core. In step 6, use run outcomes
to reason about coverage without replaying progress.

**Delegation.** Luna High traced SDK cleanup and drafted the web tests.
The first stubs missed the positional reviewer argument. We corrected
the call shape and expanded the checks beyond generator closure after
reproducing the disconnect gaps. A fresh Luna review prompted an explicit
check and documentation of observer failure.

### Step 6 — composition and coverage

The developer approved step 6 after step 5 was committed as `73526e0`.
**One successful result cannot tell us which other runs failed.** We
replayed the same Grug result and forced Skeptic to fail. The session
changed from completed to partial and the command exited 1. Grug’s bare
JSON and both reports of that result were identical in the two cases.

- **Live comparison.** At `73526e0`, we ran the [thread commands](../../README.md#compare-shared-and-independent-reviewer-threads)
  with Grug and Skeptic on a temporary two-file repository. Its README
  required an empty list for empty input. The function accessed the first
  item unconditionally and checked each new item against a growing list.
  Both modes found the empty-input defect (medium) and quadratic checks
  (low). The shared run cited lines 1–7 for the latter and the independent
  Grug run cited line 6 with a different title. One example cannot establish
  general agreement or a reliable rule for recognising duplicates.
- **Local changes.** The [session model](../../src/exp_codex_app_server/review_session.py)
  validated both live outputs. The [runner tests](../../hacks/test_review_threads_json.py)
  checked the updated producer with controlled responses. All 39 local tests
  passed. The single-result schema was unchanged. The built wheel rendered
  the complete and partial sessions with SDK and web imports blocked.
- **Consumer checks.** The [report tests](../../hacks/test_session_reports.py)
  covered duplicate findings, empty success, no matches, partial and total
  failure, and inconsistent input. Filtering the partial case to medium
  showed zero of Grug’s one finding alongside Skeptic’s failure. Both reports
  retained the original summaries. In Firefox, links to run 2 and finding 2
  reached visible targets at 1280×800 and 390×844 without external requests.

**Recommendation.** Keep the session intact. Select findings within each
successful run and carry the original counts, errors and attribution into
the presentation. No merge contract is justified yet. A valid result does
not establish whether each requested lens contributed.

**Delegation.** Luna High drafted the runner tests. We refined the fixture
so independent responses only claimed their own lens. Terra Medium checked
offline navigation. A fresh Luna review confirmed the remaining limitation
on source evidence. No change to agent guidance was needed.

## Objective check and next action

Experiments 1–6 have evidence. Saved results and sessions support
offline inspection, filtering and presentation. The two reviewers share
an operation. The [source identity objective](../../docs/architecture.md#identifying-the-reviewed-source)
remains open. Saved coordinates cannot identify the revision examined.
Session reports mark locations unverified and reject reusing one run’s
source resolver across runs.

A controlled reviewer returned identical session JSON for a whole-repository
request and a current-changes request with extra guidance. The saved outcome
alone cannot explain the request.

On 14 December 2026 the developer approved the revised direction and
experiments 7–9, then requested experiment 7.

### Step 7 — intent and source prototypes

The developer requested experiment 7 with the architectural guidance and
plan edits uncommitted over `110e631`. [Experimental prototypes](../../hacks/review_artifact.py)
combine declared intent, session outcomes and per-run captures. A controlled
session and its saved capture were reloaded in a fresh process. Separate tests
vary scope and guidance, preserve missing attribution and check partial
failure and a single run. These examples use stubs and explicit capture.

A temporary Git repository had different HEAD, index and working bytes at
the same path. [Source tests](../../hacks/test_source_artifact.py) reload
captures and exercise both reports against changed or deleted files and a
missing snapshot, with and without excerpts. Unknown and ambiguous sources
remain unverified. Only a caller-selected path is read. All 53 local tests
passed. No live Codex review ran.

**Findings.** The application can record the request and bytes it captures.
It cannot infer from a digest what Codex examined. A pinned source also
needs a retrievable snapshot and retention policy. Older JSON lacks intent
and capture metadata. Under the single-user assumption, a known working
file captured at completion is useful with the accepted risk of edits.

The first prototype associated captures by session content. Independent
sessions with identical results could therefore share a digest. The combined
prototype assigns an identity per session and rejects accidental cross-session
reuse. An independent review found that this identity and the declared intent
remain editable JSON. They do not authenticate provenance or protect against
intentional modification. A second review finding showed unbound captures
could be attached after the fact. The capture function now rejects them.

**Recommendation.** Preserve request, reviewer, run outcomes, location,
source identity and optional excerpts. Keep source association scoped to a
run and mark unknown identity explicitly. Treat the prototype format and
identifier as exploratory. The current production commands do not collect
or emit these artefacts. The design for snapshot retrieval, capture at the
reviewer boundary, durable identifiers and version compatibility remains
open. This experiment does not establish the identity of sources Codex reads.

**Delegation.** Luna High investigated source identity and built the prototypes.
We added the reloaded report matrix and single-run test. A fresh Luna review
identified the association flaws above. Terra orchestrated this step, although
the plan specifies Astra. The combined wrapper was checked separately by Luna.

### Step 8 — independent proposals

The developer requested experiment 8 after experiment 7 was committed as
`0de0d8d`. The experimental [selector](../../hacks/select_findings.py) reads
the step 7 artefact and writes a severity selection as JSON. The separate
[proposal program](../../hacks/propose_fixes.py) uses that selection and
only the source paths explicitly supplied by its caller. For example:

```sh
uv run --locked python hacks/select_findings.py review.json --severity high > selection.json
python3 hacks/propose_fixes.py selection.json --source src/example.py=/trusted/path/example.py > proposals.json
```

The source argument is optional and compares the supplied bytes with a saved
capture. Neither command changes the target. These formats and commands are
prototypes, not the production review commands or a lasting contract.

**Findings.** The selection retains request, run outcomes, counts, finding
attribution and per-location capture evidence. References include the session,
run and original finding position plus a content fingerprint and occurrence
number. Distinct findings with the same title can be traced even when their
display order changes. Position and occurrence depend on the saved artefact;
they are not durable identities across edits. Identical duplicate observations
have no intrinsic identity distinguishing them. JSON is editable and these
references do not authenticate its provenance.

The independent consumer distinguishes empty success, no severity matches,
partial coverage and total failure. It can compare explicitly supplied source
bytes with a saved digest and explain changed, missing or unverified evidence.
A matching digest does not prove what the reviewer examined. The consumer
restates the finding's recommendation as an inspectable proposal, with no
code patch: it cannot infer a concrete fix from the selection alone. Applying
changes and merging findings remain outside this experiment.

**Checks.** All 71 local tests passed. The [pipeline tests](../../hacks/test_proposal_pipeline.py)
save and reload controlled artefacts and run both commands in separate
processes. They exercise duplicate titles and reordered findings, coverage
outcomes, absent captures and a file changed after capture. The changed file's
hash was the same before and after the commands, and the saved excerpt remained
visible. The proposal consumer uses only Python's standard library. No live
Codex review ran.

**Recommendation.** Preserve selection criteria, original coverage and
per-run finding and source references across the program boundary. Keep the
selection separate from presentation. Do not adopt these experimental IDs
or JSON formats as durable contracts yet. A useful next proposal experiment
would need an explicitly chosen means of generating concrete changes and a
way to assess them; this experiment does not establish either.

**Delegation.** Luna High implemented the selector and standalone consumer;
a fresh Luna agent reviewed them and checked the subprocess pipeline. Review
and integration exposed the need to distinguish empty success from no matches,
to explain absent source captures and to carry evidence on abstention. Terra
orchestrated this step, although the plan specifies Astra.

### Step 9 — saved and live web views

The developer requested experiment 9 after experiment 8 was committed as
`292867d`. Start the experimental [web app](../../hacks/interactive_review_fastapi.py)
with a saved artefact configured at startup:

```sh
uv run --locked python hacks/interactive_review_fastapi.py --session review.json
```

Opening the page loads that artefact without starting a reviewer or creating
a live task. It displays the saved request and session, including partial
failures. Severity selection is a GET form. Source captures are bound to
their original run. No source path from the JSON is opened: the view shows a
saved excerpt when available and marks the source unavailable or unverified.
It cannot check whether the current file matches a capture.

The standalone HTML report and the live Datastar patches use shared
navigation and document rendering. A controlled live result is wrapped as
one completed session. The live shell owns progress, cancellation and the
connection; the shared renderer owns finding and run presentation. The live
operation still returns a single result, so this does not demonstrate a live
multi-run partial session or save a new artefact. Markdown session rendering
does not yet accept per-run source resolvers.

**Checks.** All 77 local tests passed, including the existing cancellation,
disconnect and restart tests and [saved/live tests](../../hacks/test_web_saved_review.py).
The tests compare controlled live and saved findings, attribution and source
status with the HTML and Markdown reports; saved tests cover partial failure,
zero matches and captured excerpts. A test with identical coordinates in two
runs confirmed each displayed only its own excerpt after both source files
were removed. In the in-app browser, a saved partial
session displayed its failure and followed a finding link; filtering to a
severity with no matches retained the failure. A controlled live review
showed two findings, filtered to one and then zero, and followed the remaining
finding link. No live Codex review ran.

**Finding and recommendation.** A shared session view is useful for saved and
live output, provided that source resolution is scoped to the run and the
live shell preserves its own controls. In the first browser check, streaming
replaced the severity controls along with navigation; the corrected patch
includes the controls, and a regression check inspects that actual patch.
Keep these changes experimental while deciding how saved sessions, source
retrieval, live multi-run outcomes and shared Markdown rendering should work.

**Delegation.** Luna High implemented the view and tests and independently
reviewed the design. Review identified the need for run-specific source
resolution and a startup-configured saved path. Browser verification exposed
the live filtering regression. Terra orchestrated, although the plan specifies
Astra.

**Next action.** Paused at checkpoint 9. Discuss the objective and unresolved
decisions before closing the plan or starting more work.

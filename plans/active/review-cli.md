# Implement the Review CLI

## Objective

Deliver the proposed `review run` and `review render` CLI as production
software: a usable installed tool for reviewing a caller-selected local
repository, including a checkout separate from the CLI installation. A saved
review must remain understandable and renderable without rerunning its
reviewers or reading source files later.

The [CLI spec](../../docs/specs/cli.md) is the authority for observable
behavior and acceptance criteria. Implement it through shared library
operations. JSON remains the interchange artifact; Markdown and standalone
HTML present the same session. Scope, reviewer coverage, run outcomes and
source uncertainty remain visible.

## Scope

Implement the proposed command contract, including:

- Repository and additive path scopes; working-tree changes; committed branch
  changes against the configured default branch; branch changes plus local
  work; explicit base/head comparisons; and pull-request changes.
- Preflight validation of reviewers, runners, strategies, options, scope
  support and applicable inputs. A reviewer with no applicable input is
  recorded as not applicable, separately from a successful empty review.
- Per-runner independent, sequential and joint execution, with request order,
  partial failures and attribution retained in the session.
- Versioned JSON, direct Markdown/HTML output, and offline rendering from
  saved JSON with severity filtering.
- Run-scoped source references and excerpts, target-contained path resolution,
  standalone safe HTML, and the documented exit and stream behavior.
- A documented installed entry point suitable for launching against a local
  checkout, including the intended `uvx` use case.
- A package that can be invoked ephemerally with `uvx` against a different
  local checkout, and whose production code, tests and documented commands
  continue to work if `hacks/` is removed.
- Bundled Codex reviewer definitions and skills ship as package resources and
  are discovered from the installed CLI package, never from the target repo.

The working tree is not locked or snapshotted. Stale findings and excerpts are
accepted; record source identity only when known, and do not claim an excerpt
matches the bytes read by a runner unless established. Keep the core
provider-independent and keep presentation and runner adapters outside it.
Do not expand this work into web UI, editing proposals, or automatic finding
deduplication.

### Production implementation location

Put production Python code in `src/exp_codex_app_server/` and configure the
installed command in the project packaging files. Do not create new files in
`hacks/` for implementation, prototypes or tests. Existing experiments in
`hacks/` may be read as references; production code must not depend on those
scripts. `hacks/` is disposable: removing it must not break package builds,
the CLI, production tests or documented production commands. Put production
tests in `tests/` as pytest-style tests, with no imports from `hacks/` and no
`unittest` dependency. Add pytest as a development dependency. Update the
lockfile, canonical test command and contributor documentation to run pytest
on `tests/` without requiring `hacks/`. Keep any existing `hacks/test_*.py`
modules focused on their experiments; do not use them to establish the
production CLI contract. Package the Codex runner's built-in reviewer
definitions and `SKILL.md` resources with the distribution. Resolve their
paths from the installed package, not from the target repository; a
same-named target skill must not satisfy or replace a bundled reviewer.

### Spec and experiment precedence

Use the CLI spec as the source of truth for command behavior. Use
[architecture](../../docs/architecture.md) to preserve agreed component
boundaries where they are consistent with that behavior. If either document
is unclear or they conflict, stop the affected implementation step and settle
the requirement in the owning documentation first.

The scripts, models and tests listed in the architecture and behaviour index
are experiments. They may guide implementation, reveal reusable code and
provide evidence about current behavior. They are not acceptance criteria,
compatibility promises or authority to narrow or change the CLI spec. When an
experiment differs from the spec, follow the spec; do not reproduce the
experimental behavior for compatibility unless a separate decision records
that requirement. Derive implementation checks from the CLI spec and use
experimental checks only when their expectations agree with it.

## Work

### Stage checkpoints

Each checkbox below is a stage. Complete its checkpoint before starting the
next stage, and record evidence here. A stage is not complete just because its
implementation or documentation change exists. Compare behavior with the
accepted CLI spec and settled architecture; while a requirement remains
proposed or a gate remains open, settle it in the owning documentation before
implementing dependent behavior.

For every stage, record:

1. **Specification check:** The stage's concrete acceptance checks, their
   outcomes, and what remains unverified.
2. **Reviews:** Grug review for unnecessary complexity, Skeptic review for
   specification alignment and credible failure cases, and Architect review
   for component boundaries and public contracts. Record findings or that no
   findings were raised; resolve actionable findings before proceeding, or
   state the reason and consequence for an accepted deferral.
3. **Enforcement:** The invariants the stage establishes and the proportionate
   mechanical checks added where practical. Record the check and evidence, or
   why an existing check suffices or enforcement would cost more than it saves.
   Do not encode unresolved requirements as policy.
4. **Plan reassessment:** Recheck every remaining stage against what was
   learned. Update scope, order, dependencies, checks and assumptions when
   implementation reveals a simpler route or invalidates the plan. Keep the
   next action current.

Checkpoint log (add a row after each stage; link detailed evidence or record
it directly):

| Stage | Specification evidence and open gaps | Grug / Skeptic / Architect findings | Invariants and mechanical enforcement | Plan changes and next action |
| --- | --- | --- | --- | --- |
| Settle contract gates | Pending | Pending | Pending | Pending |
| Establish the production test boundary | Pending | Pending | Pending | Pending |
| Package bundled Codex reviewers | Pending | Pending | Pending | Pending |
| Define shared contracts | Pending | Pending | Pending | Pending |
| Resolve targets and scopes | Pending | Pending | Pending | Pending |
| Preflight reviewer requests | Pending | Pending | Pending | Pending |
| Orchestrate sessions | Pending | Pending | Pending | Pending |
| Capture and serialize evidence | Pending | Pending | Pending | Pending |
| Implement shared report rendering | Pending | Pending | Pending | Pending |
| Expose and package the commands | Pending | Pending | Pending | Pending |
| Verify end to end | Pending | Pending | Pending | Pending |
| Close the plan | Pending | Pending | Pending | Pending |

- [ ] **Settle contract gates** — Record decisions in the owning spec or
  architecture before implementing dependent behavior. Decide the artifact
  version and compatibility policy; package and executable names; the initial
  pull-request provider and how provider/default-branch refs are discovered.
  If a decision is deferred, state the consequence: artifact serialization
  cannot be stabilized, the installed command cannot be named, or PR scope
  cannot ship against an assumed provider. Verify the plan against the updated
  docs before proceeding.
- [ ] **Establish the production test boundary** — Add production tests under
  `tests/` using pytest-style tests, add pytest to the development dependency
  group, and refresh the lockfile. Update the canonical test command and
  contributor instructions to use `uv run --locked pytest tests/` without
  requiring `hacks/`. Verify production tests import only production package
  APIs, never experimental scripts.
- [ ] **Package bundled Codex reviewers** — Store built-in reviewer definitions
  and `SKILL.md` files as package resources, include them in the built
  distribution, and make the runner resolve their paths from the installed
  package. Verify invocation with a target repo that has no local skills and
  one that has a same-named local skill; the packaged reviewer must be selected
  in both cases and the target copy must not add or replace CLI reviewers.
- [ ] **Define shared contracts** — Introduce typed request, scope/source,
  reviewer, runner, applicability, run outcome and session values based on the
  finalized decisions. Preserve the successful `ReviewResult` for explicit
  extraction. Add focused contract checks showing that requested intent,
  per-reviewer coverage, failures and resolved sources round-trip without
  relying on runner-specific output shapes. Derive contract expectations from
  the CLI spec; do not inherit experimental JSON shapes as compatibility
  requirements. Keep implementation under `src/` and add the contract checks
  under `tests/`, outside `hacks/`.
- [ ] **Resolve targets and scopes** — Implement target resolution from the
  caller's working directory and scope resolution for every selector in the
  spec. Keep `--path` additive and target-relative. Cover staged, unstaged and
  relevant untracked content for `--changes`; committed merge-base diffs for
  `--branch`; the combined branch-plus-working-tree case; explicit refs; and
  provider-backed PR refs. Verify invalid or unresolved selections fail
  before any runner starts, while the selected diff and head context are
  correctly supplied and recorded.
- [ ] **Preflight reviewer requests** — Resolve reviewer IDs and runner
  compatibility, validate scope/input support, applicability, strategies and
  runner options before execution. Check mismatched qualified selectors,
  unsupported options, duplicate strategies and unselected runners. Verify a
  supported reviewer with no matching input becomes not applicable, not a
  failure or zero-finding success.
- [ ] **Orchestrate sessions** — Implement runner grouping and each strategy's
  failure behavior. Check that independent runs all get attempted, sequential
  runs stop after the first failed applicable run, joint runs cover only
  applicable reviewers, and an all-not-applicable group starts no execution.
  Check cross-group continuation and preservation of original reviewer order
  despite concurrent completion.
- [ ] **Capture and serialize evidence** — Capture bounded excerpts only from
  the unambiguous source for the location side, reject unsafe paths and
  symlink escapes, and preserve unknown/unavailable identity explicitly.
  Serialize the full versioned session without progress or markup. Check that
  capture is run-scoped and no filesystem access is needed to validate or
  render the saved artifact.
- [ ] **Implement shared report rendering** — Render deterministic Markdown
  and complete standalone HTML from the same session used for JSON. Cover
  severity filtering, unchanged coverage/outcomes/counts, empty success,
  not-applicable reviewers and filter-with-no-matches. Check safe dynamic code
  fences, escaped review/source text, Pygments highlighting with plain-text
  fallback, embedded CSS, and navigable local HTML without external assets.
- [ ] **Expose and package the commands** — Add `run` and `render` parsing,
  selected-format-only stdout, progress/diagnostics on stderr, stdin support
  for `render`, and the specified exit codes. Install the settled executable
  and verify invocation from a different working directory against a local
  target checkout. Keep render/core usable without importing Codex or web
  modules; separate optional runner dependencies if needed. Put CLI code in
  `src/exp_codex_app_server/` and configure its entry point in project
  packaging files; do not add files under `hacks/`. Build/install the package
  and invoke it with `uvx` against a separate local checkout. Confirm the
  installed package contains the bundled reviewer resources and does not look
  for them under the target path. Update owning docs and examples to match
  actual behavior.
- [ ] **Verify end to end** — Use fake runners and temporary Git repositories
  to cover scope resolution, preflight, all strategies, partial/failed
  sessions, source capture, rendering and exit behavior against the CLI
  spec. Run focused pytest checks, then `uv run --locked pytest tests/`;
  verify the production package and tests still work when `hacks/` is absent.
  Record exact commands, results and remaining unverified provider or platform
  cases here. Treat existing experimental tests as references only where
  their expectations agree with the spec.
- [ ] **Close the plan** — Compare implementation with every success criterion,
  transfer lasting decisions to their owning docs, summarize verification,
  and remove this active plan in the same change per
  [the plan guide](../README.md#maintain-and-close-the-plan).

## Evidence

- Planning baseline: `git status --short` was clean.
- Current contract: [docs/specs/cli.md](../../docs/specs/cli.md) is Proposed;
  it explicitly leaves executable naming and artifact version policy open
  and describes provider/default-branch resolution as repository-configured.
- Experiment inventory: [docs/specs/SPEC.md](../../docs/specs/SPEC.md#review-output)
  and [docs/architecture.md](../../docs/architecture.md#shared-review-path)
  describe prototypes, not the target contract. For example,
  `review_operation.py` currently supports only `repository` and
  `current_changes`; `review_json.py` emits one `ReviewResult`;
  `review_threads_json.py` emits a separate session shape; and
  `hacks/render_review.py` renders either experimental shape offline. These
  facts help locate code and gaps; they do not constrain the implementation
  where the CLI spec requires different behavior.
- Existing architecture boundary: [docs/architecture.md](../../docs/architecture.md)
  calls for shared operations, provider-independent core, run-scoped source
  evidence and offline consumers. The user has clarified that `hacks/` is
  disposable experimentation and production must remain independent of it;
  the package should eventually be runnable with `uvx` against another local
  checkout.
- No implementation or tests were run while creating this plan.

## Next action

Resolve the contract gates first: artifact compatibility, package and
executable names, and the initial PR/default-branch resolution policy. Keep
the plan active until those choices are recorded or their deferral and
consequence are explicitly accepted. Then define the shared request/session
contracts before implementing CLI parsing or runner orchestration.

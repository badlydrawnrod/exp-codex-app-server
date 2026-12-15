# Implement the Review CLI

## Objective

Deliver the proposed `review run` and `review render` CLI as a usable tool for
reviewing a caller-selected local repository, including a checkout separate
from the CLI installation. A saved review must remain understandable and
renderable without rerunning its reviewers or reading source files later.

Success means the observable behavior in [the CLI spec](../../docs/specs/cli.md)
is implemented through shared library operations, not only by wiring the
existing experimental scripts together. JSON remains the interchange artifact;
Markdown and standalone HTML present the same session. Scope, reviewer
coverage, run outcomes and source uncertainty remain visible.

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

The working tree is not locked or snapshotted. Stale findings and excerpts are
accepted; record source identity only when known, and do not claim an excerpt
matches the bytes read by a runner unless established. Keep the core
provider-independent and keep presentation and runner adapters outside it.
Do not expand this work into web UI, editing proposals, or automatic finding
deduplication.

## Work

- [ ] **Settle contract gates** — Record decisions in the owning spec or
  architecture before implementing dependent behavior. Decide the artifact
  version and compatibility policy; package and executable names; the initial
  pull-request provider and how provider/default-branch refs are discovered.
  If a decision is deferred, state the consequence: artifact serialization
  cannot be stabilized, the installed command cannot be named, or PR scope
  cannot ship against an assumed provider. Verify the plan against the updated
  docs before proceeding.
- [ ] **Define shared contracts** — Introduce typed request, scope/source,
  reviewer, runner, applicability, run outcome and session values based on the
  finalized decisions. Preserve the successful `ReviewResult` for explicit
  extraction. Add focused contract checks showing that requested intent,
  per-reviewer coverage, failures and resolved sources round-trip without
  relying on runner-specific output shapes.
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
  modules; separate optional runner dependencies if needed. Update owning
  docs and examples to match actual behavior.
- [ ] **Verify end to end** — Use fake runners and temporary Git repositories
  to cover scope resolution, preflight, all strategies, partial/failed
  sessions, source capture, rendering and exit behavior. Run focused checks,
  then the repository suite; record exact commands, results and remaining
  unverified provider or platform cases here.
- [ ] **Close the plan** — Compare implementation with every success criterion,
  transfer lasting decisions to their owning docs, summarize verification,
  and remove this active plan in the same change per
  [the plan guide](../README.md#maintain-and-close-the-plan).

## Evidence

- Planning baseline: `git status --short` was clean.
- Current contract: [docs/specs/cli.md](../../docs/specs/cli.md) is Proposed;
  it explicitly leaves executable naming and artifact version policy open
  and describes provider/default-branch resolution as repository-configured.
- Current behavior: [docs/specs/SPEC.md](../../docs/specs/SPEC.md#review-output)
  records separate experiments. `review_operation.py` currently supports only
  `repository` and `current_changes`; `review_json.py` emits one
  `ReviewResult`; `review_threads_json.py` emits a separate session shape;
  `hacks/render_review.py` renders either experimental shape offline.
- Existing architecture boundary: [docs/architecture.md](../../docs/architecture.md)
  calls for shared operations, provider-independent core, run-scoped source
  evidence and offline consumers.
- No implementation or tests were run while creating this plan.

## Next action

Resolve the contract gates first: artifact compatibility, package and
executable names, and the initial PR/default-branch resolution policy. Keep
the plan active until those choices are recorded or their deferral and
consequence are explicitly accepted. Then define the shared request/session
contracts before implementing CLI parsing or runner orchestration.

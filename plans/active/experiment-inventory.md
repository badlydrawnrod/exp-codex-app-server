# `hacks/` experiment inventory

Inventory for [Retire obsolete experiments](retire-obsolete-experiments.md),
checked against the current checkout on 2026-12-22 and revised after the user
clarified the removal rule. `Remove` means production has an equivalent
capability or the experiment is demonstrably obsolete. `Retain` means its
capability has no production equivalent, so it remains an experiment in
progress. `Decision` means stage 2 must compare behavior before concluding
whether production really is equivalent. These are dispositions, not deletions.

The production boundary is clear: `pyproject.toml` packages `src/` and
production pytest runs from `tests/`; there is no production import of
`hacks/`. This alone does not make every experiment obsolete. The docs that
described or linked experiments before stage 3 were `README.md`, `AGENTS.md`,
`docs/specs/SPEC.md`, `docs/architecture.md`, `docs/skills.md`,
`docs/philosophy.md`, `plans/README.md`, and the historical root
`FASTAPI_DATASTAR_EXPERIMENT_PLAN.md`. The existing CLI contract in
`docs/specs/cli.md` is production-owned; criterion PKG-02 already requires
production independence from `hacks/`.

## Source files

| File | Purpose and references/callers | Initial disposition and reason |
| --- | --- | --- |
| `hacks/codex_reviewer.py` | Experimental Codex adapter used by `review_json.py`, `review_threads_json.py`, `test_review_json.py`, and `test_review_operation.py`. SPEC.md describes it. Production counterpart: `src/exp_codex_app_server/runners/codex.py`. | **Remove.** Adapter and validation now exist in the production runner; old adapter contract is only used by experimental commands. |
| `hacks/explain_repo.py` | Minimal synchronous SDK example; no repository docs or callers found. | **Retain.** No production command explains a repository; this remains a distinct SDK experiment. |
| `hacks/explain_repo_async.py` | Minimal asynchronous SDK example; no repository docs or callers found. | **Retain.** No production command exposes this direct asynchronous SDK example. |
| `hacks/explain_repo_streaming_async.py` | Minimal streaming SDK example; no repository docs or callers found. | **Retain.** Production progress callbacks are not an equivalent direct SDK streaming example. |
| `hacks/intent_artifact.py` | Provisional request-plus-result artifact; imported by artifact and proposal tests. No direct doc link found. Production session request/artifact is in `review_session.py` and `review_artifact.py`. | **Remove.** Provisional wrapper is superseded by the production session artifact; confirm whether any unique metadata is absent in stage 2. |
| `hacks/interactive_review_fastapi.py` | FastAPI/Datastar live review app. README documents it; architecture and SPEC.md point to lifecycle behavior/tests. Historical plan: `FASTAPI_DATASTAR_EXPERIMENT_PLAN.md`. No production web app counterpart. | **Retain.** The interactive web workflow, cancellation and disconnect behavior have no production equivalent. |
| `hacks/list_models.py` | SDK model-listing utility; no docs or callers found. | **Retain.** No production command lists SDK models; keep as an SDK exploration utility. |
| `hacks/propose_fixes.py` | Converts saved selection JSON and explicit sources into inspectable proposal text; no patch writing. Used by proposal tests. Architecture describes the selection/proposal prototype. No production proposal API. | **Retain.** Proposal generation has no production equivalent and remains an in-progress experiment. |
| `hacks/pyproject_reviewer.py` | Deterministic TOML reviewer used by `review_json.py` and operation tests. README and architecture describe the retained no-Codex experiment. | **Retain.** Production does not provide a TOML syntax reviewer; this experiment covers a distinct deterministic reviewer capability. |
| `hacks/render_review.py` | Offline renderer for old single-result and `SessionResult` JSON. README and SPEC.md contained usage and output descriptions before stage 3 retired those references. Production equivalents: `cli.py`, `report_view.py`, Markdown/HTML renderers and `review_artifact.py`. | **Remove.** Superseded saved-session renderer and CLI; retire its old input shape documentation with it. |
| `hacks/review_artifact.py` | Provisional combined review/session/source artifact used by selection/proposal experiments and their tests. Architecture and SPEC.md refer to it by name as a separate experiment. Production artifact is `src/exp_codex_app_server/review_artifact.py`. | **Remove.** The production artifact owns the supported session/source capture contract; experimental imports should not be kept as compatibility API. |
| `hacks/review_json.py` | Old single-result review command; README and SPEC.md documented its command, flags and output before stage 3 removed those instructions. | **Remove.** Replaced by installed `review run`; README's examples should point only to the installed CLI. |
| `hacks/review_threads_json.py` | Old session/thread command with together/separate modes; used by several artifact tests. README, SPEC.md and architecture described it before stage 3 removed those instructions. | **Remove.** Production `review run` plus session orchestration now provide run grouping and versioned outcomes; old JSON shape is not the supported contract. |
| `hacks/select_findings.py` | Provisional selection JSON producer; consumed by `propose_fixes.py`. Architecture describes it. Production `report_view.py` selects findings for reports but does not emit this selection artifact. | **Retain.** A reusable selection artifact is not a production output and the proposal experiment consumes it. |
| `hacks/skill_discovery.py` | Experimental Codex extra-skill-root discovery used by two HTML/progress examples. `docs/philosophy.md` linked it before stage 3 updated the example to the production package resource. Production resolver is `runners/skills.py`. | **Remove.** Production package-resource discovery supersedes it; preserve only production skill guidance. |
| `hacks/source_artifact.py` | Provisional independent source-capture artifact imported by its tests and proposal code. SPEC.md links a related test. Production evidence capture and artifact handling are in `review_source.py` and `review_artifact.py`. | **Remove.** Likely superseded; stage 2 should compare its digest/path validation guarantees with production before removal. |
| `hacks/use_skills.py` | Early direct skill invocation sample; no README command reference (README points to the Pydantic sample). | **Remove.** Production Codex runner owns bundled reviewer invocation. |
| `hacks/use_skills_html.py` | Early Codex-to-HTML prototype with its own result models; no direct docs found. | **Remove.** Production report path supersedes the prototype; highlighted/progress examples cover later exploration. |
| `hacks/use_skills_html_highlighted.py` | Codex review plus highlighted HTML prototype; used as input to web experiment. Architecture and the historical FastAPI plan referenced it; stage 3 removed the current architecture reference and retained historical context only. | **Remove.** Runner and standalone HTML rendering are now production capabilities; any unique live UI behavior belongs to the web experiment. |
| `hacks/use_skills_pydantic.py` | Pydantic review result sample; explicitly documented in README. | **Remove.** Production review models and CLI replace this representation example; remove its README instructions. |
| `hacks/use_skills_pydantic_debug.py` | Debug version of the Pydantic result sample; no docs/callers found. | **Retain.** Keep this distinct debugging experiment; production has no equivalent debug sample. |
| `hacks/use_skills_with_progress.py` | Async Codex progress and highlighted report prototype; used as input to web experiment. Historical plan references it. | **Remove.** Production runner exposes progress callbacks; live presentation behavior is isolated in the web app. |

## Reviewer skill copies

All seven files below compare byte-for-byte equal (`cmp`) with their
`src/exp_codex_app_server/runners/reviewer_skills/<name>/SKILL.md`
counterparts. `docs/skills.md` describes the experimental copies as runtime
inputs; `docs/philosophy.md` uses the Grug copy as an example. The package
copies are the production source of truth.

| File | Initial disposition and reason |
| --- | --- |
| `hacks/skills/aiken-drum-review/SKILL.md` | **Remove.** Identical packaged production skill. |
| `hacks/skills/emerging-patterns-review/SKILL.md` | **Remove.** Identical packaged production skill. |
| `hacks/skills/grug-review/SKILL.md` | **Remove.** Identical packaged production skill; update philosophy example. |
| `hacks/skills/nasreddin-review/SKILL.md` | **Remove.** Identical packaged production skill. |
| `hacks/skills/productionization-review/SKILL.md` | **Remove.** Identical packaged production skill. |
| `hacks/skills/sisyphus-review/SKILL.md` | **Remove.** Identical packaged production skill. |
| `hacks/skills/skeptic-review/SKILL.md` | **Remove.** Identical packaged production skill. |

## Static assets

| File | Purpose and references/callers | Initial disposition and reason |
| --- | --- | --- |
| `hacks/static/DATASTAR-LICENSE.md` | License for bundled Datastar asset; README links the directory. Used by the interactive app. | **Retain.** The license belongs to the retained web experiment's vendored asset. |
| `hacks/static/datastar-v1.0.4.js` | Local Datastar client served by the interactive app; README names the version. | **Retain.** The interactive app has no production equivalent, so keep its required client asset. |

## Experimental tests

All `hacks/test_*.py` files are outside the canonical `tests/` suite. The
production suite has corresponding coverage for the production contract,
artifact, runner, reports and CLI. Keep experimental tests only when their
subject remains in `hacks/`; do not move them into `tests/` solely to preserve
the old implementation.

| File | Subject and internal callers | Initial disposition and reason |
| --- | --- | --- |
| `hacks/test_intent_artifact.py` | `intent_artifact.py`; run as a subprocess in itself. | **Remove.** Follows the provisional intent artifact. |
| `hacks/test_interactive_review_fastapi.py` | Lifecycle tests for interactive app; linked by README, architecture and SPEC.md. | **Retain.** Tests the retained interactive workflow that production does not provide. |
| `hacks/test_proposal_pipeline.py` | End-to-end intent/artifact/selection/proposal pipeline; imports related experiment tests/fixtures. | **Retain.** Covers the retained proposal workflow, which has no production counterpart. |
| `hacks/test_propose_fixes.py` | Proposal consumer and format. | **Retain.** Tests the retained proposal experiment. |
| `hacks/test_render_review.py` | Old report CLI and production report functions. | **Remove.** Old command is superseded; production report behavior is covered under `tests/test_review_reports.py`. |
| `hacks/test_report_sources.py` | Trusted source resolution for production report functions. | **Remove.** Production source evidence/report behavior is covered by production report and artifact tests; retain no duplicate experiment fixture. |
| `hacks/test_review_artifact.py` | Provisional artifact wrapper; imports `review_threads_json`, `intent_artifact`, and artifact fixtures. | **Remove.** Follows old artifact and command formats; production artifact has `tests/test_review_artifact.py`. |
| `hacks/test_review_contract.py` | Round-trip fixture for production `ReviewResult`, imported by multiple hack tests, including retained proposal tests. | **Retain as a fixture source or extract fixtures before removal.** Its contract assertions duplicate `tests/test_review_contracts.py`, but retained experiments still import `EMPTY_REVIEW` and `TWO_LENS_REVIEW`. |
| `hacks/test_review_json.py` | Old single-result command and Codex adapter; also contains TOML reviewer checks imported by operation tests. | **Retain and split in cleanup.** Remove old command/adapter cases, but preserve the TOML reviewer cases because production has no TOML reviewer. |
| `hacks/test_review_operation.py` | Cancellation/activity behavior across old adapter, TOML reviewer and thread command. | **Retain and split in cleanup.** Keep cases for the unique TOML reviewer; production Codex cancellation/activity is covered by `tests/test_codex_runner.py` and `tests/test_orchestrate.py`. |
| `hacks/test_review_threads_json.py` | Old session command and output shape; its `ControlledReviewer` helper is imported by retained selection tests. | **Remove command tests; move the helper first.** Production orchestration/CLI tests cover session execution; retained selection tests need the helper without importing this obsolete command test module. |
| `hacks/test_select_findings.py` | Provisional selection artifact; imports artifact fixtures and report command. | **Retain.** Tests the non-production selection artifact used by proposal experiments. |
| `hacks/test_session_reports.py` | Old `SessionResult` report shape and renderer. | **Remove.** Production session/report behavior is covered by `tests/test_review_reports.py`; this file also depends on old renderer helpers. |
| `hacks/test_source_artifact.py` | Provisional source artifact capture/resolve. | **Remove.** Production source evidence is covered by `tests/test_review_artifact.py` and report tests; verify any unique behavior first. |
| `hacks/test_web_saved_review.py` | Saved and live pages in interactive app. | **Retain.** Tests saved/live behavior of the retained web experiment. |

## Repository-level reference findings

- `README.md` has the largest obsolete surface: old JSON commands, renderer,
  model examples, reviewer flags, interactive server, and Datastar details.
- `docs/specs/SPEC.md` is explicitly an index of experiment interfaces and
  includes old output contracts. Production acceptance criteria live in
  `docs/specs/cli.md`; stage 2 must preserve/move any still-current contract
  there or remove descriptions that only applied to old commands.
- `docs/architecture.md` mixes durable production boundaries with examples of
  old commands and the web experiment. Keep the boundary and shared production
  path; disposition per-experiment narrative according to stage 2 decisions.
- `docs/skills.md` should describe only the packaged production skill path if
  duplicate hack copies are removed.
- `docs/philosophy.md` uses the hack skill directory as an example; replace it
  with the package resource path or a general statement if copies are removed.
- `AGENTS.md` states experiments live in `hacks/` and distinguishes hack tests
  from the canonical suite. Revisit this guidance after retirement scope is
  settled, rather than removing the general production-test instruction.
- `plans/README.md` links the completed historical FastAPI plan. If the web
  experiment is retired, remove or archive that obsolete plan reference; if
  retained, clarify its historical status.
- `FASTAPI_DATASTAR_EXPERIMENT_PLAN.md` predates production architecture and
  contains references to files that no longer exist (`hacks/review_contract.py`,
  `hacks/review_operation.py`). **Retain as historical context** for the web
  experiment, which has no production equivalent; stage 3 should mark its
  historical status and repair or remove obsolete links/references.

## Initial classification summary

- **Remove candidates:** legacy adapters/commands/artifacts/renderers, duplicate
  skill copies, and their tests where production coverage is equivalent.
- **Retain:** experiments without a production equivalent, including the
  direct SDK examples, TOML reviewer, interactive web app, selection/proposal
  pipeline and their supporting tests/assets.
- **Split before deletion:** `test_review_json.py` and
  `test_review_operation.py` contain both superseded Codex-command tests and
  tests for the retained TOML reviewer. `test_review_threads_json.py` and
  `test_review_artifact.py` provide helpers imported by retained selection
  tests; move those helpers before removing their obsolete command/artifact
  tests. `test_review_contract.py` supplies fixtures to retained experiment
  tests; extract those fixtures or keep the helper module.

## Stage 2 capability comparison

The following production surfaces and canonical tests establish equivalent
capability for the removal candidates:

| Experiment capability | Production equivalent and evidence |
| --- | --- |
| Codex adapter, bundled reviewer loading and structured result validation | `runners/codex.py`, `runners/skills.py`, `tests/test_codex_runner.py`, and `tests/test_codex_skills.py`. All seven `hacks/skills/*/SKILL.md` files are byte-identical to packaged resources. |
| One review, multiple reviewer strategies, partial/failure accounting and saved sessions | `review_operation.py`, `orchestrate.py`, `review_session.py`, `cli.py`; `tests/test_orchestrate.py` and `tests/test_review_cli.py`. The experimental session JSON is not a supported compatibility format. |
| TOML syntax reviewer | **No production equivalent. Retain** `pyproject_reviewer.py` and its focused tests. |
| Saved request/outcomes and source evidence | `ReviewSession` plus versioned `review_artifact.py`; `tests/test_review_artifact.py`. Production records request, per-run outcomes and bounded source excerpts in one artifact. |
| Offline Markdown/HTML rendering and severity filtering | `report_view.py`, `markdown_report.py`, `html_report.py`, and `cli.py`; `tests/test_review_reports.py` and `tests/test_review_cli.py`. Raw result/session experiment formats are not compatibility contracts. |
| Package-owned skill discovery | `runners/skills.py` and `tests/test_codex_skills.py`; experimental extra-root discovery is replaced by packaged resource resolution. |
| Interactive FastAPI/Datastar workflow, live navigation and disconnect/cancel lifecycle | **No production equivalent. Retain** app, tests, asset and license. |
| Standalone saved selection artifact consumed by proposal generation | **No production equivalent. Retain** selector, proposal consumer and tests. Production report filtering does not emit a reusable selection artifact or proposals. |
| Standalone SDK examples | **No production command equivalent. Retain** the examples. A production review runner is not a replacement for direct SDK exploration. |

`review_source.py` exposes the `ReviewedSource` digest-and-resolve capability
used by `test_report_sources.py`; production report functions accept that
resolver. Experimental sidecar source capture is replaced by capture embedded
in the production session artifact. Preserve run-scoped source safety in the
production artifact tests; do not keep the obsolete sidecar format as a
compatibility promise.

## Evidence collected

- `find hacks -type f -print | sort`: 46 files listed (37 Python files,
  seven skill files and two static asset/license files).
- Repository-wide `rg` search excluding `hacks/` and `uv.lock`: docs and plans
  listed above; no production source imports `hacks/`.
- `pyproject.toml`: package entry points and package resources are under
  `src/exp_codex_app_server`; production dependencies do not name `hacks/`.
- `rg --files src/exp_codex_app_server tests`: production equivalents and
  canonical tests listed above.
- `cmp` for all seven reviewer skill pairs: all hack/package files identical.

Stage 2 compared implementation and test coverage by inspection. Tests were
not executed. Remaining cleanup includes extracting retained TOML tests and
test fixtures from modules that also cover removed interfaces.

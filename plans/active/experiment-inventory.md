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
currently describe or link experiments are `README.md`, `AGENTS.md`,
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
| `hacks/pyproject_reviewer.py` | Deterministic TOML reviewer used by `review_json.py` and operation tests. README and architecture describe the no-Codex example. | **Retain.** Production does not provide a TOML syntax reviewer; this experiment covers a distinct deterministic reviewer capability. |
| `hacks/render_review.py` | Offline renderer for old single-result and `SessionResult` JSON. README and SPEC.md contain usage and output descriptions. Production equivalents: `cli.py`, `report_view.py`, Markdown/HTML renderers and `review_artifact.py`. | **Remove.** Superseded saved-session renderer and CLI; retire its old input shape documentation with it. |
| `hacks/review_artifact.py` | Provisional combined review/session/source artifact used by selection/proposal experiments and their tests. Architecture and SPEC.md refer to it by name as a separate experiment. Production artifact is `src/exp_codex_app_server/review_artifact.py`. | **Remove.** The production artifact owns the supported session/source capture contract; experimental imports should not be kept as compatibility API. |
| `hacks/review_json.py` | Old single-result review command; README and SPEC.md document its command, flags and output. | **Remove.** Replaced by installed `review run`; README's examples should point only to the installed CLI. |
| `hacks/review_threads_json.py` | Old session/thread command with together/separate modes; used by several artifact tests. README, SPEC.md and architecture describe it. | **Remove.** Production `review run` plus session orchestration now provide run grouping and versioned outcomes; old JSON shape is not the supported contract. |
| `hacks/select_findings.py` | Provisional selection JSON producer; consumed by `propose_fixes.py`. Architecture describes it. Production `report_view.py` selects findings for reports but does not emit this selection artifact. | **Retain.** A reusable selection artifact is not a production output and the proposal experiment consumes it. |
| `hacks/skill_discovery.py` | Experimental Codex extra-skill-root discovery used by two HTML/progress examples. `docs/philosophy.md` links it. Production resolver is `runners/skills.py`. | **Remove.** Production package-resource discovery supersedes it; preserve only production skill guidance. |
| `hacks/source_artifact.py` | Provisional independent source-capture artifact imported by its tests and proposal code. SPEC.md links a related test. Production evidence capture and artifact handling are in `review_source.py` and `review_artifact.py`. | **Remove.** Likely superseded; stage 2 should compare its digest/path validation guarantees with production before removal. |
| `hacks/use_skills.py` | Early direct skill invocation sample; no README command reference (README points to the Pydantic sample). | **Remove.** Production Codex runner owns bundled reviewer invocation. |
| `hacks/use_skills_html.py` | Early Codex-to-HTML prototype with its own result models; no direct docs found. | **Remove.** Production report path supersedes the prototype; highlighted/progress examples cover later exploration. |
| `hacks/use_skills_html_highlighted.py` | Codex review plus highlighted HTML prototype; used as input to web experiment. Architecture and historical FastAPI plan reference it. | **Remove.** Runner and standalone HTML rendering are now production capabilities; any unique live UI behavior belongs to the web experiment. |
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
| `hacks/test_review_contract.py` | Round-trip fixture for production `ReviewResult`, imported by multiple hack tests. | **Remove.** Production contract tests own this coverage; old fixture can leave with its consumers. |
| `hacks/test_review_json.py` | Old single-result command and Codex adapter; imported by operation tests for helpers. | **Remove.** Both command and adapter are superseded; production runner/CLI tests cover supported behavior. |
| `hacks/test_review_operation.py` | Cancellation/activity operation behavior across old adapter, TOML reviewer and thread command. | **Decision.** Old adapter/command coverage is superseded, but TOML reviewer coverage has no production counterpart; stage 2 must preserve its relevant tests or split obsolete cases. |
| `hacks/test_review_threads_json.py` | Old session command and output shape. | **Remove.** Superseded by production orchestration/CLI tests. |
| `hacks/test_select_findings.py` | Provisional selection artifact; imports artifact fixtures and report command. | **Retain.** Tests the non-production selection artifact used by proposal experiments. |
| `hacks/test_session_reports.py` | Old session report shape and renderer. | **Remove.** Production session and report behavior are covered under `tests/`. |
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
  `hacks/review_operation.py`). It needs a stage 2 decision: delete as stale
  history or retain only after correcting/marking it historical.

## Initial classification summary

- **Remove candidates:** legacy adapters/commands/artifacts/renderers, duplicate
  skill copies, and their tests where production coverage is equivalent.
- **Retain:** experiments without a production equivalent, including the
  direct SDK examples, TOML reviewer, interactive web app, selection/proposal
  pipeline and their supporting tests/assets.
- **Decision:** mixed operation tests and any experiment where stage 2 has not
  yet established whether production provides equivalent capability.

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

The inventory has not executed experimental or production tests. Stage 2 must
validate removals against code/tests before the deletion stage.

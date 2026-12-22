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
| `hacks/intent_artifact.py` | Experimental reviewer request and result wrapper used by the saved selection/proposal pipeline and web saved-view tests. | **Retain.** The standalone selection/proposal workflow has no production equivalent, and this wrapper preserves its requested reviewer and guidance. |
| `hacks/interactive_report.py` | Extracted custom report shell imported by the retained interactive app. | **Retain.** The themed live report and Datastar controls support the web workflow with no production web equivalent. |
| `hacks/interactive_review_fastapi.py` | FastAPI/Datastar live review app. README and architecture document it; historical plan: `FASTAPI_DATASTAR_EXPERIMENT_PLAN.md`. No production web app counterpart. | **Retain.** The interactive web workflow, cancellation and disconnect behavior have no production equivalent. It now uses the production Codex runner. |
| `hacks/list_models.py` | SDK model-listing utility; no docs or callers found. | **Retain.** No production command lists SDK models; keep as an SDK exploration utility. |
| `hacks/propose_fixes.py` | Converts saved selection JSON and explicit sources into inspectable proposal text; no patch writing. Used by proposal tests. Architecture describes the selection/proposal prototype. No production proposal API. | **Retain.** Proposal generation has no production equivalent and remains an in-progress experiment. |
| `hacks/pyproject_reviewer.py` | Deterministic TOML reviewer with its own small request shape. README and architecture describe the retained no-Codex experiment. | **Retain.** Production does not provide a TOML syntax reviewer; this experiment covers a distinct deterministic reviewer capability. |
| `hacks/render_review.py` | Offline renderer for old single-result and `SessionResult` JSON. README and SPEC.md contained usage and output descriptions before stage 3 retired those references. Production equivalents: `cli.py`, `report_view.py`, Markdown/HTML renderers and `review_artifact.py`. | **Remove.** Superseded saved-session renderer and CLI; retire its old input shape documentation with it. |
| `hacks/review_artifact.py` | Experimental wrapper combining intent, session outcomes, explicit source captures and unique session identity. Used by the retained selection/proposal pipeline and saved web views. | **Retain.** Production session artifacts do not provide the reusable selection/proposal pipeline's wrapper and input format. |
| `hacks/review_json.py` | Old single-result review command; README and SPEC.md documented its command, flags and output before stage 3 removed those instructions. | **Remove.** Replaced by installed `review run`; README's examples should point only to the installed CLI. |
| `hacks/review_threads_json.py` | Old session/thread command with together/separate modes; used by several artifact tests. README, SPEC.md and architecture described it before stage 3 removed those instructions. | **Remove.** Production `review run` plus session orchestration now provide run grouping and versioned outcomes; old JSON shape is not the supported contract. |
| `hacks/select_findings.py` | Provisional selection JSON producer; consumed by `propose_fixes.py`. Architecture describes it. Production `report_view.py` selects findings for reports but does not emit this selection artifact. | **Retain.** A reusable selection artifact is not a production output and the proposal experiment consumes it. |
| `hacks/skill_discovery.py` | Experimental Codex extra-skill-root discovery used by two HTML/progress examples. `docs/philosophy.md` linked it before stage 3 updated the example to the production package resource. Production resolver is `runners/skills.py`. | **Remove.** Production package-resource discovery supersedes it; preserve only production skill guidance. |
| `hacks/source_artifact.py` | Explicit source-capture sidecar used by selection/proposal code and its tests. Production has run-scoped evidence capture, but no sidecar consumed by the retained selection workflow. | **Retain.** The proposal experiment still consumes its captured source evidence; this input has no production equivalent. |
| `hacks/use_skills.py` | Early direct skill invocation sample; no README command reference (README points to the Pydantic sample). | **Remove.** Production Codex runner owns bundled reviewer invocation. |
| `hacks/use_skills_html.py` | Early Codex-to-HTML prototype with its own result models; no direct docs found. | **Remove.** Production report path supersedes the prototype; highlighted/progress examples cover later exploration. |
| `hacks/use_skills_html_highlighted.py` | Earlier combined SDK runner and highlighted web report prototype. Its report shell was extracted to `hacks/interactive_report.py`; its runner duplicated production. | **Remove.** Production owns the Codex runner; the retained web-specific report shell remains with the interactive app. |
| `hacks/use_skills_pydantic.py` | Pydantic review result sample; explicitly documented in README. | **Remove.** Production review models and CLI replace this representation example; remove its README instructions. |
| `hacks/use_skills_pydantic_debug.py` | Debug version of the Pydantic result sample; no docs/callers found. | **Retain.** Keep this distinct debugging experiment; production has no equivalent debug sample. |
| `hacks/use_skills_with_progress.py` | Async Codex progress and highlighted report prototype; used as input to web experiment. | **Remove.** Production runner exposes progress callbacks; live presentation behavior is isolated in the web app. |

## Reviewer skill copies

All seven duplicate skill files were removed in stage 4 after byte-for-byte
comparison with the packaged production resources. Production skill files are
the source of truth.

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
| `hacks/test_experiment_fixtures.py` | Shared controlled reviewer, session builder and source fixture for retained experiments. | **Retain.** It replaces helpers formerly coupled to the retired thread command test module. |
| `hacks/test_intent_artifact.py` | `intent_artifact.py`; run as a subprocess in itself. | **Retain.** Covers the retained request/result wrapper used by selection and saved web views. |
| `hacks/test_interactive_review_fastapi.py` | Lifecycle tests for interactive app; linked by README, architecture and SPEC.md. | **Retain.** Tests the retained interactive workflow that production does not provide. |
| `hacks/test_pyproject_reviewer.py` | Focused valid, invalid and rejected-input cases for `pyproject_reviewer.py`. | **Retain.** The TOML reviewer has no production equivalent. |
| `hacks/test_proposal_pipeline.py` | End-to-end intent/artifact/selection/proposal pipeline; imports related experiment tests/fixtures. | **Retain.** Covers the retained proposal workflow, which has no production counterpart. |
| `hacks/test_propose_fixes.py` | Proposal consumer and format. | **Retain.** Tests the retained proposal experiment. |
| `hacks/test_render_review.py` | Old report CLI and production report functions. | **Remove.** Old command is superseded; production report behavior is covered under `tests/test_review_reports.py`. |
| `hacks/test_report_sources.py` | Trusted source resolution for production report functions. | **Remove.** Production source evidence/report behavior is covered by production report and artifact tests; retain no duplicate experiment fixture. |
| `hacks/test_review_artifact.py` | Experimental intent/session/source wrapper; uses controlled fixtures now extracted to `test_experiment_fixtures.py`. | **Retain.** Checks the artifact behavior needed by selection/proposal and saved web experiments. |
| `hacks/test_review_contract.py` | Shared `EMPTY_REVIEW` and `TWO_LENS_REVIEW` payloads imported by retained experiments. | **Retain as fixtures only.** Production contract assertions live in `tests/test_review_contracts.py`; the payloads seed unique web and proposal experiments. |
| `hacks/test_review_json.py` | Mixed old single-result command and TOML reviewer tests. | **Remove.** Its unique TOML cases moved to `test_pyproject_reviewer.py`; command/adapter cases are covered by production. |
| `hacks/test_review_operation.py` | Cancellation/activity behavior across old adapter, TOML reviewer and thread command. | **Remove.** The unique TOML activity case is in `test_pyproject_reviewer.py`; production cancellation/activity is covered by canonical tests. |
| `hacks/test_review_threads_json.py` | Old session command tests and the `ControlledReviewer` fixture used by selection tests. | **Remove.** The controlled reviewer and session setup moved to `test_experiment_fixtures.py`; production covers the command capability. |
| `hacks/test_select_findings.py` | Provisional selection artifact; imports retained artifact fixtures. | **Retain.** Tests the non-production selection artifact used by proposal experiments. |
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

## Cleanup outcome

Removed legacy review commands, their renderer, duplicate Codex and skill
loading adapters, early direct-review examples, and tests covered by
production. Kept the TOML reviewer, direct SDK examples, interactive web app,
and selection/proposal pipeline because production has no equivalent for
those capabilities. Extracted the app's custom report shell to
`hacks/interactive_report.py`; the app now uses the production Codex runner.

The retained selection/proposal and saved-web experiments still use the
experimental intent, review and source artifacts. Their combined workflow has
no production equivalent, so those support files and tests remain. Shared
controlled reviewer/session setup now lives in `test_experiment_fixtures.py`.
TOML reviewer tests now live in `test_pyproject_reviewer.py`.

## Stage 2 capability comparison

The following production surfaces and canonical tests establish equivalent
capability for the removal candidates:

| Experiment capability | Production equivalent and evidence |
| --- | --- |
| Codex adapter, bundled reviewer loading and structured result validation | `runners/codex.py`, `runners/skills.py`, `tests/test_codex_runner.py`, and `tests/test_codex_skills.py`. All seven `hacks/skills/*/SKILL.md` files are byte-identical to packaged resources. |
| One review, multiple reviewer strategies, partial/failure accounting and saved sessions | `review_operation.py`, `orchestrate.py`, `review_session.py`, `cli.py`; `tests/test_orchestrate.py` and `tests/test_review_cli.py`. The experimental session JSON is not a supported compatibility format. |
| TOML syntax reviewer | **No production equivalent. Retain** `pyproject_reviewer.py` and its focused tests. |
| Standalone intent, selection, proposal and explicit source artifact workflow | **No production equivalent. Retain** the artifact modules and supporting tests used by selection/proposal and saved web experiments. |
| Saved request/outcomes and source evidence | `ReviewSession` plus versioned `review_artifact.py`; `tests/test_review_artifact.py`. Production records request, per-run outcomes and bounded source excerpts in one artifact. |
| Offline Markdown/HTML rendering and severity filtering | `report_view.py`, `markdown_report.py`, `html_report.py`, and `cli.py`; `tests/test_review_reports.py` and `tests/test_review_cli.py`. Raw result/session experiment formats are not compatibility contracts. |
| Package-owned skill discovery | `runners/skills.py` and `tests/test_codex_skills.py`; experimental extra-root discovery is replaced by packaged resource resolution. |
| Interactive FastAPI/Datastar workflow, live navigation and disconnect/cancel lifecycle | **No production equivalent. Retain** app, tests, asset and license. |
| Standalone saved selection artifact consumed by proposal generation | **No production equivalent. Retain** selector, proposal consumer and tests. Production report filtering does not emit a reusable selection artifact or proposals. |
| Standalone SDK examples | **No production command equivalent. Retain** the examples. A production review runner is not a replacement for direct SDK exploration. |

`review_source.py` exposes the production `ReviewedSource` digest-and-resolve
capability. The retained proposal pipeline uses a separate experimental source
sidecar, so that sidecar remains in `hacks/` with its focused tests.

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

Stage 2 compared implementation and test coverage by inspection. Stage 4
extracted the TOML checks and controlled fixtures, removed the obsolete files,
and retained supporting artifact modules for the unique proposal workflow.
Both retained experiment tests and the production suite passed; see the
retirement plan evidence.

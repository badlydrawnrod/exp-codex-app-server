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
CLI spec and settled architecture. The developer accepted the behavioural
criteria. Settle open contract decisions in the owning documentation before
implementing dependent behavior.

For every stage, record:

1. **Specification check:** Check the acceptance IDs assigned to the stage
   in the mapping below. Record each ID's test or other evidence, command or
   scenario, outcome and any remaining gap in the checkpoint log. A test may
   cover several IDs if the evidence identifies each one.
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

### Acceptance coverage

The [behavioural acceptance criteria](../../docs/specs/cli.md#behavioural-acceptance-criteria)
are authoritative. The mapping below assigns a primary stage and identifies
the evidence to collect. It does not duplicate or change the spec. Supporting
checks may run in earlier stages and be reused when their inputs remain valid.

At the planning baseline, all IDs were unverified. Record the test name or evidence location,
command or scenario, result and any gap for each ID in the checkpoint log.
At the end-to-end stage, reconcile the IDs against the spec and rerun affected
checks. Do not close the plan with missing or failing checks unless the
developer explicitly accepts a deferral with its consequence and follow-up.

| Primary stage | Acceptance ID | Evidence to collect |
| --- | --- | --- |
| Package bundled Codex reviewers | PREF-05 | Resolve packaged reviewers against targets with missing and shadowing skills. |
| Resolve targets and scopes | SCOPE-01 | Resolve a relative target and `.` from outside the CLI checkout. |
| Resolve targets and scopes | SCOPE-02 | Check whole-tree and repeated path-only scope. |
| Resolve targets and scopes | SCOPE-03 | Check path narrowing of a change scope and access to other context. |
| Resolve targets and scopes | SCOPE-04 | Reject unsafe `--path` values before a runner starts. |
| Resolve targets and scopes | SCOPE-05 | Inspect staged, unstaged and untracked changes against HEAD. |
| Resolve targets and scopes | SCOPE-06 | Check committed branch diff, exclusion of local changes and base override. |
| Resolve targets and scopes | SCOPE-07 | Check branch plus working-tree diff. |
| Resolve targets and scopes | SCOPE-08 | Check explicit refs and head context despite local changes. |
| Resolve targets and scopes | SCOPE-09 | Check provider-resolved PR refs and recorded identity. |
| Resolve targets and scopes | SCOPE-10 | Check conflicting selectors and unresolved refs or PRs; assert no runner starts. |
| Preflight reviewer requests | PREF-01 | Check runner resolution and request order. |
| Preflight reviewer requests | PREF-02 | Reject unknown or incompatible reviewers and runner mismatches before execution. |
| Preflight reviewer requests | PREF-03 | Reject unsupported scope kinds before execution. |
| Preflight reviewer requests | PREF-04 | Record supported reviewers without matching input as not applicable. |
| Preflight reviewer requests | PREF-06 | Check strategy overrides, defaults and invalid assignments. |
| Preflight reviewer requests | PREF-07 | Check option routing, values containing `=` and invalid options. |
| Orchestrate sessions | RUN-01 | Check independent execution contexts, attempts and request order. |
| Orchestrate sessions | RUN-02 | Check sequential continuation past not-applicable reviewers. |
| Orchestrate sessions | RUN-03 | Check sequential stopping and visible unattempted reviewers. |
| Orchestrate sessions | RUN-04 | Check joint membership, outcome and attribution. |
| Orchestrate sessions | RUN-05 | Check no execution for an all-not-applicable group. |
| Orchestrate sessions | RUN-06 | Check continuation across groups after failure. |
| Orchestrate sessions | RUN-07 | Check empty success and separation of similar findings. |
| Capture and serialize evidence | ART-01 | Inspect full JSON for completed, partial and failed sessions. |
| Capture and serialize evidence | ART-02 | Check excerpt bounds, identity and relationship to reviewed bytes. |
| Capture and serialize evidence | ART-03 | Check unknown identity and changed working files without claiming a match. |
| Capture and serialize evidence | ART-04 | Check unavailable sources and lines without working-tree substitution. |
| Capture and serialize evidence | ART-05 | Check unsafe paths, symlinks and non-regular files. |
| Implement shared report rendering | REP-01 | Render from a saved artifact without the source checkout or runner. |
| Implement shared report rendering | REP-02 | Compare direct and offline reports for the same session. |
| Implement shared report rendering | REP-03 | Check fencing with backticks in source. |
| Implement shared report rendering | REP-04 | Check escaping, local navigation, embedded CSS and highlighting fallback. |
| Implement shared report rendering | REP-05 | Check exact severity filtering and unchanged counts and outcomes. |
| Expose and package the commands | CLI-01 | Check stdout format and stderr progress and diagnostics. |
| Expose and package the commands | CLI-02 | Reject severity filtering with JSON. |
| Expose and package the commands | CLI-03 | Check exit codes and output for completed, partial and failed runs. |
| Expose and package the commands | CLI-04 | Check invalid invocations produce diagnostics and no result. |
| Expose and package the commands | CLI-05 | Check invalid render input and successful rendering of partial sessions. |
| Expose and package the commands | CLI-06 | Check interruption does not require a saved outcome. |
| Expose and package the commands | PKG-01 | Invoke the built distribution with `uvx` against a separate checkout. |
| Verify end to end | PKG-02 | Build and run production tests and commands with `hacks/` absent. |
| Expose and package the commands | PKG-03 | Check core and render imports without Codex or web modules. |

The contract-gate stage settles decisions needed by these checks. The test
boundary and shared-contract stages establish the test setup and data
contracts used by later stages. They should record their own evidence without
claiming behavioural IDs have passed before the corresponding checks run.
The end-to-end stage reviews coverage of the entire matrix, and closure checks
that its evidence is current.

Checkpoint log (add a row after each stage; link detailed evidence or record
it directly):

| Stage | Specification evidence and open gaps | Grug / Skeptic / Architect findings | Invariants and mechanical enforcement | Plan changes and next action |
| --- | --- | --- | --- | --- |
| Settle contract gates | No behavioral IDs are assigned to this gate. `docs/specs/cli.md` now settles package `exp-codex-app-server`, executable `review`, artifact `format` and integer `schema_version: 1`, additive optional-field compatibility within a major version, rejection of unknown major versions, and GitHub/`origin`/`gh` resolution for default branch and PR identity/OIDs. | Grug found no complexity beasts worth flagging. Skeptic found no contract gap; runtime availability, authentication and commit-resolution failures are explicitly fail-closed before runs. Architect found no boundary issue; provider resolution remains at the CLI/provider edge and the core stays provider-independent. | No mechanical rule is proportionate for textual contract choices. Manually cross-checked CLI examples, scope-failure behavior, artifact output rules and architecture open questions against the settled decisions. | No scope or order changes. Next: establish the production test boundary, then package bundled reviewers and define shared contracts. |
| Establish the production test boundary | No behavioral IDs are assigned to this setup stage. Added `tests/test_production_boundary.py`; its imports are `exp_codex_app_server.*` only. `uv lock` resolved 23 packages and added pytest 9.2.0 plus its dependencies. `uv run --locked pytest tests/` passed (1 test). | Grug found no complexity beasts worth flagging. Skeptic found no test/production boundary leak or hidden Codex requirement. Architect found no dependency-direction issue; the smoke test imports the package API and does not load experiment modules. | Canonical pytest command targets only `tests/`; the test uses the installed/editable production package. README and AGENTS document that `hacks/` tests are experimental and outside the production suite. No additional AST import rule was added; the small test tree and focused command make the boundary direct and reviewable. | No scope or order changes. Next: package bundled Codex reviewers, then define the shared contracts. |
| Package bundled Codex reviewers | PREF-05: `tests/test_codex_skills.py::test_bundled_skill_wins_when_target_skill_is_missing_or_shadows_it` covers a target with no skill and a same-name target skill; both select the package path. `test_reviewer_registry_and_skill_files_are_package_owned` checks all seven registry entries have nonempty package resources. `uv run --locked pytest tests/` passed (4 tests). `uv build --wheel` succeeded; wheel inspection found all seven `SKILL.md` files, and importing the resolver from the wheel extracted its resource with `importlib.resources`. Live Codex execution remains unverified. | Grug found no complexity beasts worth flagging; explicit package paths avoid discovery machinery. Skeptic found no package/target substitution path; direct `SkillInput` carries the package-owned path. The real Codex app-server turn was not exercised. Architect found no boundary issue; the adapter and resources are under `runners/`, and core modules do not import them. | Reviewer IDs are defined in `runners/catalog.py`; every selected skill path is checked against an installed package resource and passed directly as `SkillInput`. The resource directory lifetime covers the Codex turn. Tests cover missing and shadowing target skills; wheel inspection and zip import verify distribution inclusion and resource extraction. | Plan order remains valid. The runner attaches explicit package resources instead of consulting target skill discovery, making shadowing independent of server enumeration. Next: define shared contracts; retain live Codex execution as an end-to-end verification gap. |
| Define shared contracts | No behavioral IDs are assigned to this setup stage. `tests/test_review_contracts.py::test_session_round_trips_intent_coverage_failures_and_resolved_sources` serializes and validates request order, path-narrowed PR scope, resolved base/head revisions and provider identity, not-applicable coverage, successful result attribution, failed-run details and partial status. The other two tests reject reordered coverage and a completed run without a result. `uv run --locked pytest tests/` passed (7 tests). | Grug found no complexity beasts worth flagging; the shared values are small Pydantic models and retain the existing `ReviewResult`. Skeptic found no actionable contract gap; selector-combination checks remain with scope resolution/preflight, where they can fail before execution. Architect found no boundary issue; request/result/source values stay in the core contract module, session and outcome validation in `review_session.py`, and Codex's input is explicitly named `RunnerReviewRequest`. | Session validators require scope intent to match the resolved scope, preserve reviewer order across applicability and coverage, align applicability with not-applicable coverage, link successful/failed coverage to corresponding run outcomes, and derive the session status from coverage. Run validation requires a result on success and an error on failure. The focused round-trip and invariant tests enforce these checks; `git diff --check` passed. | No remaining stage or dependency changes. Target/scope resolution can now populate `ResolvedScope`, and preflight can use capability declarations and typed selectors. Next: resolve targets and scopes. |
| Resolve targets and scopes | SCOPE-01: `test_target_resolves_relative_to_callers_cwd_and_dot` checks relative and `.` resolution; `resolve_request_target` places the canonical checkout path in `ReviewRequest.target`. SCOPE-02: `test_repository_and_path_only_scopes_keep_working_tree_context` checks whole-repository and selected-path requests. SCOPE-03: `test_changes_include_staged_unstaged_and_untracked_with_path_narrowing` checks a path-filtered diff and working-tree head source; runner access to the full context checkout is wired in the later orchestration stage. SCOPE-04: `test_rejects_unsafe_or_ambiguous_path_values` and `test_rejects_symlink_that_resolves_outside_target` reject unsafe selections. SCOPE-05: the changes test includes staged, unstaged and untracked input. SCOPE-06: `test_branch_excludes_local_changes_and_honors_base_override` and `test_default_branch_is_resolved_from_provider` check committed diffs, local-change exclusion, explicit base and provider default branch. SCOPE-07: `test_branch_changes_includes_committed_and_local_changes` and `test_branch_changes_starts_at_merge_base_when_default_branch_advances` cover branch plus local changes. SCOPE-08: `test_explicit_comparison_uses_selected_head_despite_working_tree_changes` checks the selected head. SCOPE-09: `test_pull_request_records_provider_identity_and_selected_commits` checks PR revisions and identity; `test_github_adapter_resolves_metadata_from_origin_with_gh` checks the `gh api` adapter with mocked responses. Live GitHub authentication and fetch behavior remain unverified. SCOPE-10: `test_rejects_conflicting_or_incomplete_scope_selectors`, `test_unresolved_ref_fails_closed_before_diff` and `test_default_branch_resolution_failure_suggests_explicit_base` cover fail-closed cases. `uv run --locked pytest tests/test_scope_resolution.py` passed (29 tests); the canonical `uv run --locked pytest tests/` passed (36 tests). | Grug found no complexity beasts worth flagging. Skeptic found no specification defect; live GitHub authentication/fetch and the later runner-to-context wiring remain unverified. Architect found no boundary issue: the GitHub adapter is separate and injected through `PullRequestProvider`; architecture now documents the owner and Git metadata side effect. | Path validation runs before diff construction; Git pathspecs are literal; external diff and text conversion are disabled. Unsafe paths, symlink escape, conflicting selectors, missing refs and provider failures have tests. `git diff --check` passed. | The provider adapter was separated from Git scope operations to retain an injectable metadata boundary. No acceptance criteria changed. Next: preflight reviewer requests. |
| Preflight reviewer requests | PREF-01: `test_resolves_default_runner_strategy_and_request_order` and `test_qualified_reviewer_selects_runner_and_required_runner_is_honored` check default and required runner resolution and request order; `test_cli_reviewer_ids_map_to_packaged_codex_skill_names` ties CLI IDs to packaged skills. PREF-02: `test_rejects_unknown_and_mismatched_reviewers_before_execution` and `test_rejects_incompatible_runner_and_unsupported_scope` cover unknown IDs, explicit runner conflicts and compatibility. PREF-03: the latter checks unsupported reviewer and runner scope kinds. PREF-04: `test_supported_reviewer_without_matching_input_is_not_applicable` and `test_all_not_applicable_group_is_retained_without_executable_members` check applicability and an empty executable group. PREF-06: `test_strategy_override_and_invalid_assignments` and `test_strategy_requires_a_default_when_no_override_exists` cover overrides, duplicates, unselected runners, unsupported strategies and missing defaults. PREF-07: `test_routes_qualified_and_unqualified_options_and_keeps_equals_in_value`, `test_rejects_invalid_runner_options`, `test_rejects_invalid_runner_option_value_before_execution` and `test_unqualified_option_must_be_supported_by_every_selected_runner` cover routing, first-`=` value preservation, invalid names/values and support across selected runners. `uv run --locked pytest tests/test_preflight.py` passed (17 tests); canonical `uv run --locked pytest tests/` passed (53 tests). | Grug found no complexity beasts worth flagging; capability declarations are small and derived from the package reviewer catalog. Skeptic found no contract defect. The preflight-to-runner integration and actual applicability rules remain for orchestration, where the resolved scope is connected to runner inputs. Architect found no boundary issue: preflight is provider/SDK-independent, receives declared capabilities and an applicability check, and returns an execution plan without owning runner invocation. | `preflight_review` completes selector, compatibility, scope/input, strategy and option validation before calling applicability and returns no runner callable. Invalid cases raise `PreflightError`; tests exercise those fail-closed paths. Capability declarations derive reviewer IDs from the package-owned Codex skill catalog. `git diff --check` passed. | No acceptance criteria or stage order changed. The resolved plan retains all requested reviewers in order and gives orchestration only applicable members per runner group; all-not-applicable groups remain visible with no executable reviewers. The next stage must connect resolved scope/context and the Codex skill-ID mapping to runner execution, and supply real applicability checks for any input-specific reviewer. Next: orchestrate sessions. |
| Orchestrate sessions | RUN-01: `test_independent_runs_use_separate_contexts_and_keep_request_order` starts both attempts, confirms separate context IDs, deliberately completes them out of order and verifies ordered outcomes despite one failure. RUN-02: `test_sequential_skips_not_applicable_reviewers_and_shares_context_when_supported` continues after a not-applicable reviewer and reuses a declared shared context; `test_sequential_runner_without_shared_context_gets_separate_contexts` checks the fallback. RUN-03: `test_sequential_stops_after_failure_and_marks_later_reviewers_not_attempted` preserves an earlier success, the failure and later unattempted coverage. RUN-04: `test_joint_run_includes_only_applicable_reviewers_and_preserves_attribution` checks membership, one outcome and reviewer attribution. RUN-05: `test_all_not_applicable_joint_group_starts_no_runner_and_completes` confirms no runner mapping is needed or invoked. RUN-06: `test_failure_in_one_runner_group_does_not_prevent_another_group` checks cross-group continuation. RUN-07: `test_similar_findings_stay_in_separate_runs_and_empty_success_is_success` preserves repeated findings in separate runs and distinguishes an empty success. `test_committed_review_runner_receives_selected_head_context_and_diff` checks the runner sees the selected commit and diff while the original checkout stays on its branch with its local edits. `tests/test_codex_runner.py` checks selected-diff and path guidance. `uv run --locked pytest tests/test_orchestrate.py tests/test_codex_runner.py` passed (13 tests); canonical `uv run --locked pytest tests/` passed (66 tests). Live Codex execution remains unverified. | Grug found no complexity beasts worth flagging; strategy branches follow the accepted table and share a small runner invocation helper. Skeptic found no specification defect. The live Codex turn and real third-party runner context reuse remain unverified; Codex declares that it does not reuse context for sequential strategy. Architect found no boundary issue: orchestration calls injected runner functions, consumes provider-independent contracts and owns only execution order, coverage and temporary selected-head context. | Independent outcomes are collected and sorted by request index; each gets a separate context ID. Sequential stops on the first failed applicable run and marks remaining applicable requests not attempted; shared IDs are used only when the runner declares support. Joint receives applicable members once. Exceptions become failed outcomes except interruption, which propagates. Committed refs use a detached worktree cleaned up in `finally`; tests confirm original branch/files and worktree registry. `git diff --check` passed. | `RunnerDefinition.supports_shared_context` makes the sequential reuse condition explicit. This stage also closes the earlier runner-to-selected-head context gap by staging committed contexts in detached worktrees and passing the resolved scope and diff to the Codex adapter. No acceptance criteria changed. Next: capture and serialize evidence. |
| Capture and serialize evidence | ART-01: `tests/test_review_artifact.py::test_versioned_json_ignores_optional_unknown_fields_and_rejects_other_major` and `test_json_preserves_failed_session_outcomes` exercise full versioned JSON; `tests/test_review_contracts.py::test_session_round_trips_intent_coverage_failures_and_resolved_sources` covers a partial session with findings and attribution. ART-02/03: `test_capture_is_bounded_identity_aware_and_survives_source_removal` checks three surrounding lines, digest, explicit unknown identity, unknown reviewed-byte relationship, and offline round-trip after deleting the source. ART-04/05: `test_unavailable_base_revision_never_uses_working_tree_content` checks no working-tree substitution and retained revision identity; `test_capture_rejects_unsafe_missing_and_nonregular_paths` checks traversal, absolute, escaping symlink, directory, missing file, unavailable lines, and permitted in-target symlink. Focused `uv run --locked pytest tests/test_review_artifact.py tests/test_review_contracts.py` passed (8 tests); canonical `uv run --locked pytest tests/` passed (71 tests). CLI integration and proof of exact runner-read bytes remain for later stages; the artifact correctly records that relationship as unknown. | Grug found no complexity beasts worth flagging; source selection is per side and evidence is copied into the session. Skeptic found no remaining source-substitution case in the covered paths; exact runner-byte matching remains explicitly unknown. Architect found no boundary issue; capture and interchange live in a core artifact module and renderers can consume the saved session without source access. | Capture rejects unsafe path syntax, resolves symlinks and enforces target containment before reading, requires a regular readable file, bounds line context, records a content digest and emits an explicit unavailable context on failure. Session JSON is deterministic and version checked; unknown optional fields are ignored and unknown major versions are rejected. Focused and canonical tests plus `git diff --check` enforce these invariants. | No acceptance criteria or stage order changed. `review_artifact.py` owns the reusable capture and JSON boundary; CLI orchestration will call capture before serialization in the command stage. Next: implement shared report rendering from saved sessions. |
| Implement shared report rendering | REP-01/02: `tests/test_review_reports.py::test_file_and_saved_artifact_reports_are_identical_without_checkout` serializes and reloads a session, removes its checkout, and compares direct and offline Markdown/HTML byte-for-byte. REP-03: `test_markdown_fence_exceeds_backtick_run_in_excerpt` checks a four-backtick fence around a three-backtick excerpt. REP-04: `test_html_is_standalone_escaped_navigable_and_highlights_known_code` checks a complete local document, embedded CSS, navigation and return links, HTML escaping, Pygments output and plain-text fallback for an unknown extension. REP-05: `test_exact_filter_keeps_coverage_outcomes_and_original_counts`, `test_filter_with_no_matches_is_distinct_from_empty_success`, and `test_unavailable_context_and_empty_success_remain_explicit` check exact filtering, retained original counts/summaries/coverage/failures, no-match distinction, empty success, and unavailable context without code. Invalid severity on a no-run session is covered by `test_invalid_severity_is_rejected_even_without_runner_outcomes`. Focused `uv run --locked pytest tests/test_review_reports.py` passed (7 tests); canonical `uv run --locked pytest tests/` passed (78 tests). | Grug found no complexity beasts worth flagging after session rendering was added to the shared report path. Skeptic found no specification defect in offline rendering; exact CLI direct-versus-render integration remains for the command stage. Architect found no boundary issue: presentation consumes shared session/evidence values and invokes no runner or source resolver for saved sessions. | Severity values are validated even with no run outcomes; filtering retains sections and original counts. Captured text is escaped/highlighted as text, unknown lexers use escaped plain text, and report tests verify that source checkout deletion does not affect output. `git diff --check` passed; report and canonical tests enforce these invariants. | No acceptance criteria or stage order changed. Markdown and standalone HTML now render the shared `ReviewSession` alongside the legacy inputs. Next: expose and package the commands. |
| Expose and package the commands | CLI-01: `tests/test_review_cli.py::test_run_writes_only_selected_report_and_progress_to_stderr` checks Markdown-only stdout and stderr progress; `test_direct_and_offline_reports_match_and_render_reads_stdin` compares direct/offline output and exercises stdin. CLI-02/04: `test_invalid_invocation_has_diagnostic_and_no_result` rejects severity with default JSON and emits no result. CLI-03: `test_run_writes_only_selected_report_and_progress_to_stderr`, `test_partial_run_emits_session_and_returns_one`, and `test_failed_run_emits_artifact_and_returns_one` cover exit 0 for completed, 1 for partial/failed, and selected output. CLI-05: `test_invalid_artifact_emits_no_report` rejects malformed input; `test_render_partial_artifact_from_file_succeeds` renders a valid failed session; stdin is covered above. CLI-06: `test_interrupt_returns_130_without_output` checks stop without an artifact. PKG-01: `uv build --wheel` succeeded; `uvx --from ./dist/exp_codex_app_server-0.1.0-py3-none-any.whl review --help` launched the packaged entry point, and `review run /tmp/review-cli-target-r9nvsm31 --reviewer definitely-unknown` resolved an external target then failed during preflight as expected. A live Codex review through uvx was not run. PKG-03: `test_core_and_render_imports_do_not_load_codex_or_web_modules` passed in a clean subprocess. Focused CLI tests passed (9); canonical `uv run --locked pytest tests/` passed (87). | Grug found no complexity beasts worth flagging. Skeptic found no implementation defect; the package invocation check did not exercise a live Codex turn, and CLI no-applicability exit behavior is covered at orchestration level rather than through a bundled CLI reviewer. Architect found no meaningful boundary or public-contract issue; CLI coordinates shared operations, and Codex remains lazily imported. | The installed script is `review`; parser paths map to shared request/scope contracts. Output is buffered until a complete session/report is ready, and progress stays on stderr. Invalid input yields no stdout; partial/failed runs serialize outcomes and use exit 1; valid offline rendering exits 0. `tests/test_review_cli.py` checks stream separation, status codes, stdin/file input, direct/offline equivalence, interruption and import boundaries. `uv build --wheel` and `git diff --check` passed. | README and architecture now describe the production CLI. No acceptance IDs or stage order changed. CLI no-applicability has no current built-in input-specific reviewer, so its command-level exit case remains for the end-to-end stage with a controlled catalog/runner. Next: verify end to end, reconcile the full acceptance matrix, and test with `hacks/` absent. |
| Verify end to end | Reconciled every mapped ID against its preceding checkpoint evidence: SCOPE-01–10 in target/scope tests, PREF-01–07 in preflight and bundled-skill tests, RUN-01–07 in orchestration tests, ART-01–05 in artifact/contract tests, REP-01–05 in report tests, and CLI-01–06/PKG-03 in CLI tests. `tests/test_review_end_to_end.py::test_cli_changes_scope_runs_fake_reviewer_and_captures_source` passes a selected diff through CLI, fake runner and source capture; `test_cli_all_not_applicable_session_completes_without_loading_runner` confirms exit 0 without loading a runner. Focused end-to-end tests passed (2); the canonical `uv run --locked pytest tests/` passed (92). PKG-01: the first live `uvx` turn surfaced a strict-schema 400 (missing `additionalProperties: false`). The Codex adapter now builds a strict schema, records turn error details, and registers the package's `reviewer_skills/` directory with `skills/extraRoots/set` for the ephemeral App Server process. After rebuilding, `uvx --from ./dist/exp_codex_app_server-0.1.0-py3-none-any.whl review run /tmp/review-cli-uvx-target-qvpnvhb4 --reviewer grug` completed with exit 0 and Grug's expected summary. A second live run against `/tmp/review-cli-shadow-target-siklhypx`, containing a same-named target skill instructing `TARGET_SHADOWED`, also completed with exit 0 and the packaged Grug summary; the target instruction did not replace it. PKG-02: a fresh project copy `/tmp/review-cli-final-no-hacks-m2iwh7g6` excluded `hacks/`; `uv sync --locked`, 92 production tests, `.venv/bin/review --help`, and `uv build --wheel` all succeeded. Authenticated GitHub/`gh` metadata and PR resolution remain unverified; mocked-provider checks pass. | Grug found no complexity beasts worth flagging. Skeptic found no remaining implementation defect; the real Codex turn exposed and verified the schema and skill-root issues described above. Architect found no meaningful boundary issue: SDK schema normalization stays in the Codex adapter, and the ephemeral extra-root registration is runner-owned and does not persist target or user configuration. | `test_codex_output_schema_is_strict_compatible` enforces closed objects, required fields and removed defaults. `test_packaged_skill_root_is_registered_for_app_server_process` checks the exact process-level registration; existing packaged-resource and shadowing checks remain. Full production tests, live wheel runs and a fresh no-`hacks/` copy verify the connected behavior. `git diff --check` passed. | Added Codex-compatible strict schema generation and ephemeral package skill-root registration based on live `uvx` failures; no acceptance IDs or stage order changed. No mapped acceptance gap remains. Live authenticated GitHub provider behavior is still unverified. Next: close the plan after a final acceptance/closure review and remove the active plan in the same change. |
| Close the plan | Pending | Pending | Pending | Pending |

- [x] **Settle contract gates** — Record decisions in the owning spec or
  architecture before implementing dependent behavior. Decide the artifact
  version and compatibility policy; package and executable names; the initial
  pull-request provider and how provider/default-branch refs are discovered.
  If a decision is deferred, state the consequence: artifact serialization
  cannot be stabilized, the installed command cannot be named, or PR scope
  cannot ship against an assumed provider. Verify the plan against the updated
  docs before proceeding.
- [x] **Establish the production test boundary** — Add production tests under
  `tests/` using pytest-style tests, add pytest to the development dependency
  group, and refresh the lockfile. Update the canonical test command and
  contributor instructions to use `uv run --locked pytest tests/` without
  requiring `hacks/`. Verify production tests import only production package
  APIs, never experimental scripts.
- [x] **Package bundled Codex reviewers** — Store built-in reviewer definitions
  and `SKILL.md` files as package resources, include them in the built
  distribution, and make the runner resolve their paths from the installed
  package. Verify invocation with a target repo that has no local skills and
  one that has a same-named local skill; the packaged reviewer must be selected
  in both cases and the target copy must not add or replace CLI reviewers.
- [x] **Define shared contracts** — Introduce typed request, scope/source,
  reviewer, runner, applicability, run outcome and session values based on the
  finalized decisions. Preserve the successful `ReviewResult` for explicit
  extraction. Add focused contract checks showing that requested intent,
  per-reviewer coverage, failures and resolved sources round-trip without
  relying on runner-specific output shapes. Derive contract expectations from
  the CLI spec; do not inherit experimental JSON shapes as compatibility
  requirements. Keep implementation under `src/` and add the contract checks
  under `tests/`, outside `hacks/`.
- [x] **Resolve targets and scopes** — Implement target resolution from the
  caller's working directory and scope resolution for every selector in the
  spec. Keep `--path` additive and target-relative. Cover staged, unstaged and
  relevant untracked content for `--changes`; committed merge-base diffs for
  `--branch`; the combined branch-plus-working-tree case; explicit refs; and
  provider-backed PR refs. Verify invalid or unresolved selections fail
  before any runner starts, while the selected diff and head context are
  correctly supplied and recorded.
- [x] **Preflight reviewer requests** — Resolve reviewer IDs and runner
  compatibility, validate scope/input support, applicability, strategies and
  runner options before execution. Check mismatched qualified selectors,
  unsupported options, duplicate strategies and unselected runners. Verify a
  supported reviewer with no matching input becomes not applicable, not a
  failure or zero-finding success.
- [x] **Orchestrate sessions** — Implement runner grouping and each strategy's
  failure behavior. Check that independent runs all get attempted, sequential
  runs stop after the first failed applicable run, joint runs cover only
  applicable reviewers, and an all-not-applicable group starts no execution.
  Check cross-group continuation and preservation of original reviewer order
  despite concurrent completion.
- [x] **Capture and serialize evidence** — Capture bounded excerpts only from
  the unambiguous source for the location side, reject unsafe paths and
  symlink escapes, and preserve unknown/unavailable identity explicitly.
  Serialize the full versioned session without progress or markup. Check that
  capture is run-scoped and no filesystem access is needed to validate or
  render the saved artifact.
- [x] **Implement shared report rendering** — Render deterministic Markdown
  and complete standalone HTML from the same session used for JSON. Cover
  severity filtering, unchanged coverage/outcomes/counts, empty success,
  not-applicable reviewers and filter-with-no-matches. Check safe dynamic code
  fences, escaped review/source text, Pygments highlighting with plain-text
  fallback, embedded CSS, and navigable local HTML without external assets.
- [x] **Expose and package the commands** — Add `run` and `render` parsing,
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
- [x] **Verify end to end** — Reconcile every acceptance ID with the spec and
  checkpoint evidence. Use fake runners and temporary Git repositories
  to cover scope resolution, preflight, all strategies, partial/failed
  sessions, source capture, rendering and exit behavior against the CLI
  spec. Run focused pytest checks, then `uv run --locked pytest tests/`;
  verify the production package and tests still work when `hacks/` is absent.
  Record exact commands, results and remaining unverified provider or platform
  cases here. Treat existing experimental tests as references only where
  their expectations agree with the spec.
- [ ] **Close the plan** — Check the acceptance mapping for complete, current
  evidence or explicitly accepted deferrals. Compare implementation with every success criterion,
  transfer lasting decisions to their owning docs, summarize verification,
  and remove this active plan in the same change per
  [the plan guide](../README.md#maintain-and-close-the-plan).

## Evidence

- Planning baseline: `git status --short` was clean.
- Planning-time contract: [docs/specs/cli.md](../../docs/specs/cli.md) was
  Proposed and left executable naming and artifact version policy open; it
  described provider/default-branch resolution as repository-configured. The
  contract gate above records how those questions were settled.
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
- Contract gate completed on 2026-12-16: the CLI spec and architecture now
  record the distribution/executable names, schema v1 compatibility policy,
  and initial GitHub provider/default-branch/PR resolution behavior. This was
  a documentation-only stage; no implementation, tests or live GitHub/`gh`
  integration were run. Provider runtime behavior remains to be verified by
  the scope-resolution and end-to-end stages.
- Production test boundary completed on 2026-12-17: added pytest as a dev
  dependency and refreshed `uv.lock`; added a package-only pytest smoke test;
  updated README and AGENTS to use `uv run --locked pytest tests/`. The
  canonical command passed with 1 test. The initial assertion expected an
  exact formatting string and failed; it was narrowed to verify the rendered
  title and content, after which the suite passed. `git diff --check` passed.
  No Codex credentials or `hacks/` files were needed.
- Bundled reviewer packaging completed on 2026-12-17: moved the production
  Codex adapter, reviewer registry and resource resolver under
  `src/exp_codex_app_server/runners/`; copied all seven reviewer `SKILL.md`
  files there as package resources; updated architecture and skill-location
  docs. `uv run --locked pytest tests/` passed (4 tests), including PREF-05's
  missing-skill and same-name-shadow cases. `uv build --wheel` succeeded; a
  wheel inspection found all seven resources, and a zip import verified
  `importlib.resources` can expose a skill path from the built wheel. No live
  Codex turn was run, so the SDK's runtime handling of package-owned `SkillInput`
  paths remains unverified for the end-to-end checkpoint.

## Next action

The contract gates, production test boundary, bundled reviewers, shared
contracts, target/scope resolution, reviewer preflight, session orchestration,
evidence capture/serialization, shared report rendering, command packaging
and end-to-end verification are settled. The next action is the closure review:
reconcile the evidence and runtime limits against the success criteria, then
remove this active plan in the same change if no acceptance gap remains.

- Command/package stage completed on 2026-12-17: added the installed `review`
  entry point, `run` and `render` parsing, direct and offline report flow,
  stdout/stderr separation, exit behavior, stdin support, and lazy Codex
  adapter loading. Added nine CLI tests and updated README/architecture.
  `uv run --locked pytest tests/test_review_cli.py` passed (9 tests), canonical
  `uv run --locked pytest tests/` passed (87 tests), `uv build --wheel`
  succeeded, and `git diff --check` passed. `uvx` launched the built wheel and
  resolved a separate temporary Git target before rejecting an intentionally
  unknown reviewer. No live Codex turn or real authenticated GitHub PR was
  exercised. CLI-level all-not-applicable behavior remains for a controlled
  reviewer catalog in end-to-end verification.
- End-to-end stage completed on 2026-12-17: added connected CLI tests for
  `--changes` diff delivery, fake-runner findings, captured source evidence,
  unknown reviewed-byte identity and all-not-applicable completion without
  loading a runner. Focused `uv run --locked pytest
  tests/test_review_end_to_end.py` passed (2); canonical
  `uv run --locked pytest tests/` passed (89). In a temporary project copy
  with `hacks/` excluded, `uv sync --locked`, all 89 production tests,
  `.venv/bin/review --help`, and `uv build --wheel` succeeded. The built wheel
  was also invoked through `uvx` against a separate local checkout; it loaded
  the packaged reviewer and produced the specified failed-session artifact
  after the live Codex turn returned a failed status. Successful live Codex
  output and authenticated GitHub/`gh` behavior remain unverified; provider
  and runner behavior is covered by deterministic fakes and mocks. No scope,
  acceptance IDs or ordering changed. Next: closure review.
- Live runtime follow-up on 2026-12-17: the first packaged `uvx` review exposed
  an API 400 because Codex strict output mode requires `additionalProperties:
  false` on every object. The adapter now builds a strict schema and retains
  Codex's structured turn error in failed outcomes. A successful strict-schema
  run still did not apply the named skill, so the runner now registers its
  package resource directory with the App Server's process-level
  `skills/extraRoots/set` request before starting the thread. Rebuilt `uvx`
  runs completed both against a separate checkout and against a checkout with
  a same-named `grug-review` skill; both returned the package Grug summary.
  Added strict-schema and extra-root request tests. `uv run --locked pytest
  tests/` passed (92), and the fresh no-`hacks/` copy passed all 92 tests,
  `review --help`, and wheel build. Live GitHub authentication remains
  unverified. Next: closure review.
- Reported `agent15` runtime follow-up on 2026-12-17: the same local-source
  `uvx --from .` command repeatedly failed with a generic result, while a
  freshly built wheel succeeded. This isolated stale local-source caching in
  `uvx`: uv's default build cache did not track edits under `src/`. Added
  `[tool.uv].cache-keys` for `pyproject.toml`, Python source and packaged Markdown
  skills. The exact `uvx --from . review run /home/rhyde/Projects/agent15/
  --reviewer grug` command then rebuilt the package and completed with exit 0.
  Added fallback diagnostics and tests for App Server turns that omit their
  structured error. `uv lock --check` passed; `uv run --locked pytest tests/`
  passed (94); `uv build --wheel` succeeded. README now documents the local
  source invocation. The failed Codex turn's underlying App Server cause could
  not be recovered from its event, but the stale package cache caused the
  repeated outcome and the cache-key fix resolves it.

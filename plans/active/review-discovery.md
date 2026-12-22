# Review discovery

## Objective

Let people and programs find the registered reviewers and runners that the
installed `review` command can use, without a target checkout, credentials or
runner startup. Success means the CLI exposes stable text and JSON discovery,
accurate registered capabilities, compact cross-references in help, and the
specified diagnostics and exit codes.

## Scope

Implement the proposed contract in [review-discovery.md](../../docs/specs/review-discovery.md)
and keep it indexed by [SPEC.md](../../docs/specs/SPEC.md). The accepted `review
run` behavior remains the source of capability names and validation semantics.
Discovery uses the same registered reviewer, runner and option definitions as
execution; it does not inspect a target or report live availability.

Skeptic review found one concrete readiness gap: current `ReviewerDefinition`
and `RunnerDefinition` have no description fields, and runner option
definitions have no description field either. The accepted contract now
requires descriptions to belong to the registered definitions, allows
reviewer text to come from packaged metadata, and requires runner and option
descriptions alongside their registered definitions. Implementation must not
add a second discovery-only capability catalog.

The detailed discovery contract has been accepted. Reviewer IDs are globally
unique and reviewer JSON includes every listed capability field. Runner
configuration selection and recording remain explicitly deferred and outside
this plan. Current preflight resolves reviewers from a global
`Mapping[str, ReviewerDefinition]`, consistent with the accepted identity
rule.

## Work

1. [x] Resolve the discovery contract decisions and update the owning spec
   with accepted descriptions, JSON fields and ID semantics. Keep runner
   profiles and configuration selection separate.
2. [x] Add descriptive metadata to the registered definitions (or establish an
   equivalent single source in the existing registry) and expose deterministic
   reviewer and runner discovery data from those catalogs. Validate reviewer
   and runner compatibility in both directions, matching preflight behavior.
3. Add `review reviewers` and `review runners` text and JSON commands,
   including runner detail, filtering, sorting, output stream behavior and
   error handling. Ensure the paths load catalogs without resolving a target
   or importing/starting runner implementations.
4. Update CLI help to point to reviewer and runner discovery and show the
   runner detail command. Add focused tests for discovery records, stable JSON,
   filtering, empty results, outside-repository use, no runner startup,
   malformed/unknown inputs and stdout/stderr/exit behavior.
5. Run the production suite and map current evidence to every accepted DISC
   criterion. Resolve any mismatch with the spec before closing this plan.

## Acceptance coverage

Owning spec: [review-discovery.md](../../docs/specs/review-discovery.md).
The detailed contract is accepted. Criteria below remain unverified until
implementation evidence is collected.

| Acceptance ID | Stage | Verification to collect |
| --- | --- | --- |
| DISC-01 | 3 | Invoke `review reviewers` outside a repository; exit 0, all registered IDs/descriptions/compatible runners appear, and no runner starts. |
| DISC-02 | 3 | Filter with a registered runner; only compatible reviewers appear, including successful empty result behavior. |
| DISC-03 | 3 | Unknown runner and unsupported format each exit 2, diagnose on stderr, and leave stdout empty. |
| DISC-04 | 2–3 | Reviewer JSON has accepted versioned fields, stable ID/capability order, and the same filter semantics as text. |
| DISC-05 | 2–3 | A multi-runner reviewer appears once with every compatible runner and its required runner. |
| DISC-06 | 4 | `review run --help` shows how to discover reviewer and runner IDs. |
| DISC-07 | 3 | A same-named skill in a target repository does not affect registered discovery. |
| DISC-08 | 3 | Invoke `review runners` outside a repository; exit 0 with registered IDs and descriptions and no runner probe/start. |
| DISC-09 | 3 | Registered runner detail exposes accepted capabilities, compatible reviewers, strategies, default strategy and option descriptions. |
| DISC-10 | 3 | Unknown runner detail exits 2, diagnoses on stderr, and leaves stdout empty. |
| DISC-11 | 2–3 | Runner list and detail JSON use accepted versioned shapes and stable ordering. |
| DISC-12 | 4 | `review runners --help` shows how to inspect a runner. |

## Stages

- [x] Accept the detailed discovery contract — reviewer identity, full
  reviewer JSON fields and description ownership are recorded in the spec;
  runner configuration remains deferred.
- [x] Expose registered metadata — use one registry source for capability and
  description data; verify bidirectional compatibility and stable discovery
  records with unit tests.
- [ ] Implement discovery commands — cover DISC-01–05 and DISC-07–11 with
  command-level tests for human and JSON output, offline behavior and errors.
- [ ] Update help and verify the full behavior — cover DISC-06 and DISC-12,
  then run `uv run --locked pytest tests/` and record results for all DISC IDs.
- [ ] Close the plan using `plans/README.md`.

## Evidence

Contract and metadata stages have completed. Discovery command acceptance
checks remain unverified:

- `src/exp_codex_app_server/cli.py` currently registers only `run` and
  `render`; `_catalogs()` is the shared source for execution definitions.
- `src/exp_codex_app_server/runners/definitions.py` declares the current
  Codex runner, reviewers and option names. Reviewer IDs are currently global
  keys in `CODEX_REVIEWER_DEFINITIONS`.
- `src/exp_codex_app_server/review_contract.py` capability models do not
  currently carry descriptions. `RunnerOptionDefinition` in `preflight.py`
  stores a name and validator, not a description.
- Existing production tests in `tests/` cover preflight capability and
  option validation; discovery-specific evidence remains to be added.
- `docs/specs/review-discovery.md` now records accepted reviewer ID uniqueness,
  complete reviewer capability JSON, registered description ownership and
  deferred runner configuration/profile discovery.
- `uv run --locked pytest tests/test_discovery.py tests/test_preflight.py` —
  passed, 22 tests. Covers registered descriptions, stable discovery records,
  sorted option metadata, catalog key checks and compatibility in both
  directions, plus existing preflight behavior.

## Next action

Implement the reviewer and runner discovery CLI commands and their command
level acceptance checks. The metadata and stable record helpers are in place;
runner configuration selection and recording stay out of scope.

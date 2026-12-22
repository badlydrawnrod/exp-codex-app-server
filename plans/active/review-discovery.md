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
3. [x] Add `review reviewers` and `review runners` text and JSON commands,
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
- [x] Implement discovery commands — cover DISC-01–05 and DISC-07–11 with
  command-level tests for human and JSON output, offline behavior and errors.
- [ ] Update help and verify the full behavior — cover DISC-06 and DISC-12,
  then run `uv run --locked pytest tests/` and record results for all DISC IDs.
- [ ] Close the plan using `plans/README.md`.

## Evidence

Contract, metadata and command stages have completed. Help checks and the full
suite remain to be run:

- `src/exp_codex_app_server/cli.py` now handles reviewer listing, runner
  listing and runner detail using registered definitions only. The paths do
  not resolve a target or construct a runner.
- `src/exp_codex_app_server/discovery.py` supplies stable JSON-ready records
  and rejects catalog key or bidirectional compatibility mismatches.
- `uv run --locked pytest tests/test_review_cli.py tests/test_discovery.py` —
  passed, 31 tests. Covers text and JSON commands, outside-repository use,
  filtering including empty results, multi-runner compatibility, ordering,
  target skill isolation, no runner startup, unknown IDs, unsupported format
  and output streams. No gaps found for DISC-01–05 or DISC-07–11.
- `git diff --check` — passed.
- DISC-06 and DISC-12 are pending CLI help updates and have no evidence yet.

## Next action

Update help with discovery cross-references, verify DISC-06 and DISC-12, then
run the full production suite. Runner configuration selection and recording
stay out of scope.

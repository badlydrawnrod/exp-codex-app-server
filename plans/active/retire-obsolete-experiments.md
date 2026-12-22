# Retire obsolete experiments

## Objective

Reduce the maintenance and navigation cost of `hacks/` by removing experiments
that no longer provide unique evidence or answer an open engineering question.
Readers should find the supported production workflow in the README, specs and
contributor guidance without being sent to retired scripts.

Remove an experiment only when production provides an equivalent capability.
Keep every experiment whose capability has no production equivalent: it is
still in progress, even if its question otherwise appears old. Retain its
supporting tests, fixtures and vendored assets. Remove supporting material
only with an experiment that has an equivalent production capability. Record
the comparison and reason for each disposition in the inventory.

## Scope

- Review every file and subdirectory under `hacks/`, including scripts, tests,
  skills and static assets.
- Check active and historical plans, package/build inputs, tests, and all docs
  and repository guidance that mention experiments.
- Keep the production CLI contract in `docs/specs/cli.md` authoritative. Move
  any still-relevant production behaviour out of experiment descriptions before
  removing those descriptions.
- Preserve unresolved design questions and accepted decisions in their owning
  docs. Remove obsolete experimental usage instructions and stale links from
  `README.md`, `AGENTS.md`, `docs/`, and `plans/README.md` as appropriate.
- Do not change production behaviour as part of this cleanup.

## Work

1. Inventory all `hacks/` files and classify each as remove, retain, or needs a
   decision. For each, record its purpose, callers and docs, equivalent
   production capability, unique evidence or open question, and any supporting
   test, fixture or asset.
2. Check classification against the current production implementation and
   contracts, especially the CLI, session artifacts, renderers, selection,
   source evidence and interactive workflow. Resolve factual questions from
   code and tests; keep consequential scope or evidence decisions explicit.
3. Prepare documentation changes from the final inventory. Remove obsolete
   command examples and experiment-specific descriptions; update architecture,
   behaviour index, skills guidance, README, `AGENTS.md`, and plan guidance so
   supported workflows and remaining experiments are accurately described.
   Retain lasting production contracts and the rationale for still-open work.
4. Remove classified experiments and only their dependent tests, fixtures,
   vendored assets and historical plan material. Remove empty directories and
   repair links. Leave retained experiments and their purpose discoverable.
5. Check repository references and production independence, then close this
   plan with the evidence and any retained exceptions.

## Acceptance coverage

This is a repository cleanup plan, not a production behaviour change; it does
not add or alter acceptance IDs in the CLI contract.

| Criterion | Stage | Verification to collect |
| --- | --- | --- |
| Every file under `hacks/` has a documented disposition and evidence-based reason. | 1–2 | Complete inventory; no unclassified files. |
| Removed experiments have no stale references in docs, plans or repository guidance, and supported workflows remain clear. | 3–4 | Search repository text for retired paths and inspect edited docs and links. |
| Production does not depend on removed files, and retained experiments are not presented as production contracts. | 2–5 | Inspect package/build/test references and run the production suite after removal. |

## Stages

- [x] Inventory `hacks/` and trace repository references. See
  [experiment inventory](experiment-inventory.md); all 46 files have an
  initial disposition and repository references are recorded.
- [ ] Confirm dispositions against current production behavior and open
  decisions; record any unresolved consequential decision before deletion.
- [ ] Update documentation and repository guidance to remove retired
  experiment usage and preserve production contracts.
- [ ] Delete obsolete experiments and dependent material; repair links and
  verify production independence.
- [ ] Close the plan using `plans/README.md`.

## Evidence

Stage 1 complete against the current checkout on 2026-12-22. The user clarified
that any experiment without a production equivalent must be retained as
in-progress work; the [experiment inventory](experiment-inventory.md) reflects
that rule. It records all 46 files, initial
dispositions, repository references, production counterparts and stage 2
questions. No tests were run; this stage was read-only apart from the plan and
inventory edits.

## Next action

Compare each inventory recommendation with production behavior and tests,
using equivalent capability as the removal gate. Keep experiments with no
production equivalent, including the web app and selection/proposal pipeline;
then check for unique behavior in tests and artifacts before preparing
documentation or deletion changes.

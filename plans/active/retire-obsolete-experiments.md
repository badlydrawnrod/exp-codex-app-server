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
- [x] Confirm dispositions against current production behavior and open
  decisions; record any unresolved consequential decision before deletion.
  The [inventory's stage 2 comparison](experiment-inventory.md#stage-2-capability-comparison)
  found no open scope decision; it records test/helper extractions needed in
  the deletion stage.
- [x] Update documentation and repository guidance to remove retired
  experiment usage and preserve production contracts. The README now presents
  the installed CLI as the supported workflow and lists only retained
  experiments as in progress. The behaviour index, architecture, contributor
  guidance, Repo OS philosophy, plan guide and FastAPI history no longer
  describe retired commands as current interfaces.
- [x] Delete obsolete experiments and dependent material; repair links and
  verify production independence. Removed legacy review commands and renderers,
  duplicate Codex/skill discovery code and skill copies, and obsolete tests.
  Retained the unique web and selection/proposal workflows with their support.
  The web app now uses the production Codex runner.
- [ ] Close the plan using `plans/README.md`.

## Evidence

Stages 1–4 complete against the current checkout on 2026-12-22. The user
clarified that any experiment without a production equivalent must be retained
as in-progress work; the [experiment inventory](experiment-inventory.md)
reflects that rule. It records all 46 files, repository references, production
counterparts, dispositions and helper dependencies. Stage 3 changed
documentation; stage 4 removed files and extracted the retained TOML tests and
shared experiment fixtures. `uv run --locked pytest hacks/` passed (46 tests).
`uv run --locked pytest tests/` passed (103 tests). A repository search found
no current documentation or code references to removed command modules, and
`git diff --check` passed.

## Next action

Close the plan: compare the final inventory with every remaining file under
`hacks/`, check current references and package independence, and record the
final retained experiments and verification evidence.

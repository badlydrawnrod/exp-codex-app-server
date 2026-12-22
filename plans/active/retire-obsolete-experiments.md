# Retire obsolete experiments

## Objective

Reduce the maintenance and navigation cost of `hacks/` by removing experiments
that no longer provide unique evidence or answer an open engineering question.
Readers should find the supported production workflow in the README, specs and
contributor guidance without being sent to retired scripts.

An experiment is a removal candidate when its useful capability is implemented
in production or its question is no longer relevant, it is not required by a
production build or test, and its source or fixtures do not preserve unique
evidence needed by an open decision. Retain experiments that still meet all
three tests or whose retirement would erase material evidence. Supporting tests,
fixtures and vendored assets follow the disposition of the experiment that uses
them. Record the reason for each removal or retention in the inventory during
the work.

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

- [ ] Inventory `hacks/` and trace repository references.
- [ ] Confirm dispositions against current production behavior and open
  decisions; record any unresolved consequential decision before deletion.
- [ ] Update documentation and repository guidance to remove retired
  experiment usage and preserve production contracts.
- [ ] Delete obsolete experiments and dependent material; repair links and
  verify production independence.
- [ ] Close the plan using `plans/README.md`.

## Evidence

Not started. Record the checked tree, inventory, search commands, production
test result and any unverified retained or unresolved items at each checkpoint.

## Next action

Start with a complete inventory of `hacks/` and a repository-wide reference
search. Compare each experiment with the production implementation before
choosing its disposition; the existing docs establish that `hacks/` is outside
the production dependency boundary but do not establish that every experiment
is now unnecessary.

# Implementation plans

A plan is a temporary record that lets another person or agent resume work
without the original conversation. Look in `plans/active/` if present. Check
the relevant plan against the checkout before resuming. The completed
[FastAPI experiment](../FASTAPI_DATASTAR_EXPERIMENT_PLAN.md) is historical.

## When to create a plan

Use a plan for meaningful sequencing, an investigation that informs later
steps or a likely handoff. A small change can proceed from the objective and
a suitable check.

Before substantial planning, apply the
[Skeptic questions](../hacks/skills/skeptic-review/SKILL.md#before-substantial-planning).
Test the objective against a concrete case. Resolve factual questions from
the repository or a small experiment. Make routine choices independently.
If a decision materially changes the plan, settle it with the requester or
agree what deferral would mean before committing to the affected steps.
Continue independent work.

## Write a resumable plan

Copy the [template](template.md) to `plans/active/<topic>.md`, creating the
directory when needed. State who benefits, observable success criteria,
behaviour to preserve and relevant references. Sequence the work by dependency.
Give each checkpoint a setup, action and expected result. Keep the first
feasible next action current and record significant decisions with reasons.

For example, a saved-report experiment could use a fixture with two findings
and no Codex credentials. Check that both titles and reviewer names appear
in the rendered output and that rendering never starts a review. Separately
check that a malformed fixture produces a useful error.

## Maintain and close the plan

Record [verification evidence](../docs/engineering.md#verification-evidence)
as work proceeds. Before reporting completion or preparing the final PR,
compare the results with every success criterion. Keep the plan active with a
next action for outstanding decisions or verification gaps unless the developer
agrees to defer them. Record any agreed deferral, consequence and follow-up.

Transfer lasting decisions to the relevant spec or architecture document.
Summarise the evidence in the change description. Remove the completed active
plan in the same change unless the developer requests a historical record.
Keep any such record outside the active directory.

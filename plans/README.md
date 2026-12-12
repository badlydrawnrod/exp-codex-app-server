# Implementation plans

Look in `plans/active/` if present. Check the relevant plan against the
checkout before resuming. The [FastAPI experiment](../FASTAPI_DATASTAR_EXPERIMENT_PLAN.md)
is historical.

## When to create a plan

Use a plan for dependent steps, an investigation that shapes later work or a
handoff. For a small change, start with the objective and a check.

Before substantial planning, apply the
[Skeptic questions](../hacks/skills/skeptic-review/SKILL.md#before-substantial-planning).
Resolve factual questions locally. If a decision materially changes the plan,
settle it with the requester or agree the consequences of deferral before
committing to affected steps. Continue independent work.

Copy the [template](template.md) to `plans/active/<topic>.md`, creating the
directory as needed. Keep enough context to resume without the conversation.

## Maintain and close the plan

Keep decisions, [evidence](../docs/engineering.md#verification-evidence) and
the next action current. Take these steps before reporting completion or preparing the final PR.

1. Compare results with each success criterion. Keep the plan active for
   unresolved decisions or gaps unless the developer agrees to defer them.
   Record any deferral, consequence and follow-up.
2. Transfer lasting decisions to the owning spec or architecture document.
   Summarise verification in the change description.
3. Remove the completed plan in the same change. Keep a historical copy
   outside the active directory only on explicit request.

# Implementation plans

Look in `plans/active/` if present. Check the relevant plan against the
checkout before resuming. The [FastAPI and Datastar experiment record](../FASTAPI_DATASTAR_EXPERIMENT_PLAN.md)
is historical documentation for an in-progress experiment; it is not a
resumable implementation plan.

## When to create a plan

Use a plan for dependent steps, an investigation that shapes later work or a
handoff. For a small change, start with the objective and a check.

Before substantial planning, apply the
[Skeptic questions](../.agents/skills/skeptic-review/SKILL.md#before-substantial-planning).
Resolve factual questions locally. If a decision materially changes the plan,
settle it with the requester or agree the consequences of deferral before
committing to affected steps. Continue independent work.

Copy the [template](template.md) to `plans/active/<topic>.md`, creating the
directory as needed. Keep enough context to resume without the conversation.

## Trace acceptance criteria

For plans that implement or change a spec, link the owning spec and map its
acceptance IDs to the stages that will verify them. Use a traceability matrix
when there are multiple criteria or dependent stages. A small change can name
the relevant IDs and checks directly.

| Acceptance ID | Stage | Verification to collect |
| --- | --- | --- |
| SCOPE-04 | Resolve targets and scopes | Unsafe `--path` values are rejected before any runner starts. |

At each stage checkpoint, record the test or evidence location, command or
scenario, result and any gap for the assigned IDs. One check may cover several
IDs if the evidence names them. Keep checks unverified until they have run.
Update the mapping when the spec or plan changes.

Before closure, compare the mapping with the current spec and check that every
applicable ID has passing, current evidence. Record any developer-accepted
deferral with its consequence and follow-up. Recheck evidence when code,
fixtures, configuration or criteria change.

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

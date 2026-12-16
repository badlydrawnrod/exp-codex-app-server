# Engineering guidance

## Make components predictable

Start with a working example of the same kind. Match names, layout, entry
points, inputs, outputs, errors and tests where responsibilities match.
Keep implementation details local. Avoid empty files or layers added for
symmetry.

**Try using the new component from the example alone.** Can you find it,
connect a compatible input and verify the result? Make exceptions visible
at the point of use. For example, check the [JSON shape](specs/SPEC.md#review-output)
before connecting a runner to a consumer.

- Use idiomatic Python, typed inputs and explicit ownership of state,
  resources and cancellation. Validate external data at the boundary.
- Share code when concrete callers need the same behaviour. Keep competing
  experiments independent. Justify new dependencies by the work they remove.
- Trace changed data through validation, serialisation and a consumer.
  Check empty results, errors and attribution.

### Check a tool from the caller’s perspective

- Can a person or program read the output in a documented, standard format
  and select just the information needed? Check that another tool can use
  it without parsing display text.
- Can callers distinguish failure from an empty result? Give programs a
  structured reason and people enough context to recover, including a
  corrective action when known.
- Do the CLI, web app and Python API share the same operation and invariants?
  Use deterministic code for validation and mechanical work. Reserve agent
  judgement for questions that need it.
- For operations that change state, offer a preview where practical. Recheck
  preconditions before applying a change. If the target has changed in a way
  that invalidates the proposal, stop and report the conflict. Never silently
  overwrite someone else’s work.

### Enforce agreed conventions mechanically

Prevent mistakes by design where practical. Automate routine corrections
with formatters. Consider scaffolding for repeated setup. Use static analysis
for dependency rules, structural checks for layout and contract tests for
compatible behaviour.

Choose the [simplest reliable check](../.agents/skills/mechanical-enforcement/SKILL.md).
Show that a representative mistake fails and a legitimate variation passes.
Diagnostics should identify the component, expectation, actual result and fix.

## Specifications

Before changing behaviour callers should rely on, update the
[owning spec](specs/SPEC.md) with the outcome, edge cases and rationale.
For a one-off experiment, a question and a check can suffice. Leave an
accurate spec alone when refactoring or restoring documented behaviour.

| Status | When to use it |
| --- | --- |
| Proposed | A decision remains open. |
| Accepted | The developer explicitly approved the requirement. Record the decision and scope. |
| Deferred | The decision was explicitly postponed. |
| Superseded | A later decision replaced it. Link the replacement. |

A proposal alone grants no authority to implement it. A request to implement
a proposal authorises the work. Its status can remain proposed. Reuse prior
approval. Resolve conflicts with accepted requirements before changing them.
Track implementation and verification separately.

### Make behaviour verifiable

For a lasting contract, include explicit behavioural acceptance criteria in
the owning spec. Give each criterion a stable ID and state the observable
outcome for a named input or situation. Make clear which command, option or
operation the criterion applies to so it can be read independently.

Use Given/When/Then for interactions where the sequence matters. Tables or
short invariants work well for simpler cases. Include relevant success,
failure, empty and boundary cases. Keep unresolved decisions visible and
avoid specifying implementation details unless they are part of the contract.

For example, a criterion for an invalid `--path` should name `--path`, describe
the invalid value and say that no runner starts. Use the ID when linking the
criterion to [plan verification](../plans/README.md#trace-acceptance-criteria).

## Writing for people and agents

Update the document that owns the answer. Keep progress in the request or
[active plan](../plans/README.md), commands in the [README](../README.md),
behaviour in [specs](specs/SPEC.md), boundaries in [architecture](architecture.md)
and motivation in [philosophy](philosophy.md). Link to the answer elsewhere.

Use [Diátaxis](https://diataxis.fr/) to distinguish a first success, a task,
reference facts and explanation. Include only what helps the reader.
Apply [ISO 24495-1](https://www.iso.org/standard/78907.html) by checking
whether readers can find, understand and use what they need. Use task headings,
put prerequisites first and show how to recognise success.

## Verification evidence

Choose a check that could expose failure of the requested outcome. Test
observable behaviour with fixtures or stubs where possible. Claims about a
browser or live Codex require exercising that integration.

Record the checked commit or local changes, relevant inputs, commands or
manual scenarios, outcomes and gaps in the plan, change description or reply.
Include relevant untracked or ignored inputs. Keep inputs stable. Before
reusing evidence, compare code, configuration, dependencies, fixtures and
criteria. Rerun affected checks when uncertain. Leave unverified checkpoints
open and continue independent work.

## Consolidate proven experiments

Experiments reduce uncertainty. Consolidation turns the knowledge gained from experiments into a coherent implementation.

When consolidating:

- Treat existing experiments and their results as engineering evidence.
- Start from accepted architectural decisions and current behaviour.
- Identify proven capabilities, shared responsibilities and remaining material uncertainties.
- Use Skeptic to challenge assumptions, Grug to challenge unnecessary complexity, and Architect or API review to examine consequential boundaries.
- Prefer a small, working end-to-end implementation over a comprehensive design.
- Propose further experiments only when their results could materially change an outstanding engineering decision.
- Defer questions that do not obstruct the current outcome.
- Protect established contracts and boundaries with proportionate mechanical checks.

Do not confuse an unresolved design question with an implementation blocker.

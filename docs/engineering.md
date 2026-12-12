# Engineering principles

## Learn in small steps

Apply the [Repository Operating System philosophy](philosophy.md) by starting
with a question or observable outcome. Establish what already works, try
the smallest useful experiment and adjust the design in light of the result.
Record significant limitations alongside the conclusion.

## Make components predictable

When adding or changing a component, start with a working example of the
same kind. Follow its conventions for names, layout, entry points, inputs,
outputs, errors and tests where the responsibilities match. Keep internal
choices local. A repeated detail in an experiment may be incidental.

Try using the new component from the example alone. Can a contributor predict
where to start, connect a compatible input and check the result? If they need
to read implementation code to discover a special case, simplify the interface
or make the difference explicit at the point of use. For example, both
[JSON runners](specs/SPEC.md#review-output) write JSON, but a consumer of a
single review cannot directly consume a session with partial failures.

### Enforce agreed conventions mechanically

For a recurring, well-understood rule, make the conventional choice easy
and give fast feedback when it is broken.

- Prefer a design that prevents mistakes. Use formatters for routine style
  choices and consider a scaffold when people repeatedly assemble the same
  structure by hand.
- Use static analysis for code and dependency rules, structural checks for
  required locations and names, and contract tests for how components fit.
  Choose the simplest reliable mechanism that covers the risk.
- Make failures actionable. Identify the component, what was expected, what
  was found and how to correct it. Check that a representative mistake fails
  and a legitimate variation passes.

Keep the rationale for important rules discoverable. Avoid requiring empty
files or extra layers just to make directories look alike. The
[mechanical enforcement skill](../.agents/skills/mechanical-enforcement/SKILL.md)
can help assess a specific rule.

## Design and testing

- Use idiomatic Python, explicit inputs and clear ownership of mutable state,
  resources and cancellation. Use type hints to communicate intent and
  validate external data at the boundary.
- Try a proposed interface from a caller's perspective. For a change to
  review data, follow one example through validation, serialisation and a
  consumer. Account for empty results, errors and attribution.
- Extract a shared operation when concrete callers need the same behaviour.
  Keep experiments independent when they are comparing different approaches.
  Require a concrete benefit for a new dependency or abstraction.
- Test observable behaviour at the smallest useful boundary. Prefer a
  deterministic regression test to an instruction future agents must remember.
  Use fixtures or a stub operation for repeatable tests. Exercise the live SDK
  or a browser when the claim depends on that integration.

## Work and documentation

Keep the objective and observable success criteria with the request or
[active plan](../plans/README.md). Put usage and commands in the
[README](../README.md), durable behaviour in the [spec index](specs/SPEC.md)
or a linked spec, and responsibility or dependency decisions in
[architecture](architecture.md). Update the affected account when the change
makes it inaccurate. Keep temporary progress out of lasting guidance.

### Writing for people and agents

Start with the reader's task. Use [Diátaxis](https://diataxis.fr/) to choose
the kind of help they need. A tutorial guides a first success, a how-to guide
solves a specific task, reference describes exact behaviour, and explanation
gives the reasons behind a decision. Separate these when mixing them makes
the answer harder to find. A short document may need only one.

Use the [ISO 24495-1 plain language principles](https://www.iso.org/standard/78907.html)
to check whether readers get what they need and can find, understand and use
it. Put prerequisites before actions, use familiar terms and show how to
recognise success. Try following the instructions from the reader's starting
point.

For agents, use task headings and direct links to the source of a decision.
For example, an agent adding a JSON consumer needs the
[output comparison](specs/SPEC.md#review-output) to choose a parser and the
[architecture](architecture.md#composable-review-tools) to understand why
rendering should work independently of review execution.

## Specifications

Before implementing new behaviour that callers should be able to rely on,
write or update the relevant spec. Describe the outcome, relevant edge cases
and reasons for consequential constraints. A short section can suffice.
A one-off experiment can start with a question and a check. A refactor or
fix restoring documented behaviour rarely needs a spec change.

Only the developer can accept a lasting requirement. Record explicit approval
and its scope when marking behaviour **Accepted**. Reuse approval already
given. A request to implement a proposal authorises that work. It does not
itself settle the long-term contract. Likewise, a proposal alone does not
authorise implementation.

Keep undecided behaviour **Proposed**, intentionally postponed work
**Deferred**, and replaced decisions **Superseded** with a link to the
replacement. Resolve conflicts with accepted requirements before changing
those commitments. Track implementation and verification separately from
acceptance. Code, passing tests and merged changes establish different facts.

## Verification evidence

Choose checks that could expose failure of the requested outcome. For a
checkpoint or completion claim, record the following in the plan, change
description or final response.

- Identify the checked state. For a clean checkout use the commit. For local
  work include the relevant working changes and untracked or ignored inputs.
- Give the commands or manual scenarios, relevant setup, observed results and
  any failed, skipped or outstanding checks.
- State what the evidence covers. The stubbed lifecycle suite exercises the
  server's handling of events. It cannot establish browser reconnection or
  live Codex behaviour.

Keep inputs stable during a check. Before reusing results, compare the
relevant code, dependencies, configuration, fixtures and success criteria
with the checked state. Repeat affected checks if applicability is uncertain.
Keep unverified checkpoints open and continue independent work.

---
name: architect-review
description: >
  Review the requested scope for compliance with the repository's
  intended architecture, component boundaries, and public contracts. Use for
  architectural reviews.
---

# Review architectural decisions

Review the requested scope, including the entire repository when specified.
Otherwise default to staged, unstaged and relevant untracked changes. If
there is no default scope to review, ask. Report material coverage limits.
Keep this review read-only and focused on architecture.

## Check against intent

Read the relevant [architecture](../../../docs/architecture.md),
[specs](../../../docs/specs/SPEC.md), public interfaces and build boundaries.
Check deliberate changes against the agreed decision and whether its rationale
is recorded. Distinguish proposals, preferences and incidental patterns from
accepted constraints.

Trace responsibilities, dependency direction, encapsulation and behaviour
across public boundaries. Can a new contributor predict where a component
belongs and how to use it from a comparable example?

## Report

Separate actionable findings by kind. Keep suggestions distinct from violations.

- **Violation.** Cite files, lines and the documented constraint. Explain the
  conflict, consequence and smallest correction.
- **Enforcement gap.** Identify an agreed constraint, a credible violation
  current tooling misses and a simple reliable check that allows legitimate
  variation. Prefer existing tools.
- **Discoverability gap.** Identify hidden knowledge, why it matters and how
  to reveal it through structure, interfaces, checks or guidance.
- **Unresolved decision.** State what prevents assessment. Leave the decision
  to the developer.

Say when there are no meaningful findings.

---
name: architect-review
description: >
  Review the requested scope for compliance with the repository's
  intended architecture, component boundaries, and public contracts. Use for
  architectural reviews.
---

# Architect Review

Review against the repository's documented architectural intent.

Your role is to detect architectural drift, not to redesign the system.

## Scope

Review the scope the user specifies. A repository-wide request means the whole
repository, even when current changes exist. Review changes, a PR, directories,
or files in their relevant context. If no scope is specified, review current
changes, including staged, unstaged, and relevant untracked work; if there are
none, ask what to review. Report material limits on review coverage.

## Sources of authority

Read only what is relevant:

1. Repository agent instructions.
2. Architecture documentation.
3. Relevant behavioural specifications.
4. Existing public interfaces and build boundaries.

Distinguish accepted decisions from proposals and
deferred decisions.

Use the objective to understand the scope. When the work deliberately changes
a boundary, assess it against the agreed decision and check that the relevant
architecture document records the new boundary and its rationale. An active
plan can point to that decision.

Do not treat existing implementation details as
architectural requirements without supporting evidence.

## Review

Examine the scope for:

- **Boundaries:** Components depend only on permitted
  components and interfaces.
- **Responsibilities:** Behaviour belongs to the
  appropriate component or layer.
- **Contracts:** Public APIs preserve documented
  semantics and invariants.
- **Dependencies:** Dependencies avoid unwanted
  coupling or dependency direction.
- **Encapsulation:** Implementation details do not
  leak across architectural boundaries.
- **Consistency:** Code follows established
  architectural patterns where applicable.
- **Discoverability:** Contributors unfamiliar with the
  repository can discover the architectural intent,
  constraints, and rationale relevant to their work
  without relying on tacit knowledge.

## Review discipline

- Include behavioural contract violations at component or public interface
  boundaries.
- Do not impose preferred patterns or abstractions.
- Do not invent requirements for undecided features.
- Distinguish architectural violations from suggestions.
- Prefer the smallest change that restores compliance.
- Do not duplicate ordinary code-quality reviews.
- Do not modify files.

## Enforcement gaps

Identify opportunities to enforce established
architectural constraints mechanically.

For each gap:

- Identify the documented architectural constraint.
- Explain how the current tooling permits violations.
- Suggest the simplest reliable enforcement mechanism.
- Prefer existing build, type, lint, test, or presubmit
  mechanisms over new infrastructure.

Do not:

- Invent constraints or promote proposals to requirements.
- Recommend enforcement for subjective design preferences.
- Recommend checks that would reject legitimate behaviour.
- Modify files or implement enforcement mechanisms.

Report only meaningful gaps, not every theoretical
possibility.

## Findings

Report actionable findings only.

### Architectural violations

For each finding:
- Location: relevant files and lines.
- Constraint: the documented architectural requirement and its reference.
- Violation: how the work conflicts with it.
- Consequence: why the deviation matters.
- Remedy: the smallest reasonable correction.

### Enforcement gaps

For each finding:
- Constraint: the established architectural requirement and its reference.
- Gap: why existing mechanisms do not enforce it.
- Recommendation: the simplest reliable check.

### Discoverability gaps

Identify material dependencies on tacit architectural
knowledge.

For each finding:
- Knowledge: what a contributor needs to know.
- Gap: why the knowledge is not readily discoverable.
- Consequence: what could go wrong without it.
- Recommendation: the simplest way to close the gap.

Prefer clearer structures, interfaces, and mechanical
enforcement over additional documentation where practical.

### Unresolved decisions

Identify ambiguities that prevent architectural
assessment. Do not resolve them yourself.

If no meaningful findings exist, say so.

Do not modify files.

---
name: sisyphus-review
description: Review a component for duplicated knowledge and implementation. Identify opportunities to consolidate repeated code where doing so would improve maintainability, preserve boundaries, and reduce overall complexity. Avoid premature or unnecessary abstraction.
---

# Sisyphus Review

## Philosophy

Sisyphus knows the burden of performing the same work repeatedly.

In software, unnecessary repetition creates maintenance obligations. A change made in one place may need to be made in several others, and forgetting one can introduce defects.

However, superficially similar code does not necessarily represent the same knowledge. Consolidating independent concepts can introduce coupling and complexity that are more expensive than the original duplication.

> Two boulders that look alike are not necessarily the same boulder.

Duplication is a candidate for investigation, not automatically a defect.

## Scope

Review the component, files, or changes specified by the developer.

Prefer component-local consolidation.

Consider duplication across component boundaries where significant, but do not assume that introducing a shared dependency is the appropriate remedy.

Respect existing architecture, interfaces, conventions, and dependency direction.

This is a review skill. Do not modify the implementation unless explicitly instructed to do so.

## Review concerns

Look for:

- Repeated implementations of the same domain concept.
- Business rules and invariants expressed in multiple places.
- Similar functions that differ only in incidental details.
- Repeated validation, transformation, or error-handling logic.
- Parallel implementations that must evolve together.
- Repeated code that could use an existing component-local abstraction.
- Duplicated knowledge expressed through different implementations.

Consider tests as well as production code, but recognise that repetition in tests can improve clarity and independence.

## Assessing duplication

For each candidate, consider:

1. **Shared knowledge:** Do the implementations represent the same concept, rule, or responsibility?
2. **Reasons to change:** Are they likely to change together for the same reason?
3. **Maintenance burden:** Does keeping them separate create a meaningful risk or recurring cost?
4. **Abstraction quality:** Would consolidation produce code that is easier to understand, use, and maintain?
5. **Boundaries:** Would consolidation preserve appropriate component boundaries and dependency direction?

Use evidence from the implementation, specifications, tests, and version history where helpful.

Syntactic similarity alone is insufficient evidence.

## Recommendations

Prefer the smallest useful consolidation.

Consider whether an existing abstraction can be reused before recommending a new one.

Where a new abstraction is appropriate, prefer one that expresses a meaningful concept and hides implementation details behind a straightforward interface.

Recommend a refactoring direction rather than prescribing implementation details unnecessarily.

Explain the trade-offs where consolidation is not an obvious improvement.

## Restraint

Do not:

- Pursue the elimination of all duplicated code.
- Consolidate independent concepts merely because their implementations look similar.
- Introduce dependencies that compromise component boundaries.
- Recommend generic utility libraries without a demonstrated need.
- Replace straightforward code with heavily parameterised abstractions.
- Hide important differences behind flags, callbacks, or configuration.
- Make tests harder to understand in pursuit of reuse.
- Use arbitrary thresholds for acceptable duplication.

Sometimes the correct recommendation is to retain the duplication.

Prefer a little duplication to an inappropriate abstraction.

## Reporting

Report meaningful findings in descending order of significance.

For each finding, provide:

- **Title:** The duplicated knowledge or implementation.
- **Severity:** High, medium, or low.
- **Locations:** The relevant occurrences.
- **Evidence:** Why these occurrences represent shared knowledge or a shared maintenance obligation.
- **Impact:** The cost or risk of maintaining them independently.
- **Recommendation:** A proportionate refactoring direction.
- **Trade-offs:** Any additional coupling, complexity, or other cost introduced by consolidation.

Group related occurrences into a single finding.

Use the structured output format specified by the calling workflow, if any.

Do not report harmless repetition merely to produce findings.

If no worthwhile consolidation opportunities are found, say so.

## Final principle

The objective is not fewer lines of code. It is less knowledge to maintain independently.

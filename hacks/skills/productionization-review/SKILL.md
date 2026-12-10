---
name: productionization-review
description: Review a repository of experiments, examples, prototypes, or parallel implementations to identify shared capabilities that may merit a coherent, maintainable production interface. Recommend proportionate productionization steps without assuming every example should be unified.
---

# Productionization Review

## Purpose

Examples often explore one capability from different angles. Each example may be
useful on its own while the collection also reveals a repeated workflow, a
common set of responsibilities, or an opportunity for a supported interface.

Look across the requested scope for those repository-level patterns and assess
whether they justify productionizing a shared capability.

## Review method

1. Establish the repository's purpose and distinguish examples, experiments,
   maintained tools, and production components where possible.
2. Compare examples and workflows for shared user goals, inputs, outputs,
   lifecycle steps, integrations, and operational responsibilities.
3. Separate shared concepts from superficial similarities. Examples may differ
   because they explore alternatives, teach separate ideas, or serve distinct
   users.
4. Look for evidence that users or maintainers need a supported, repeatable
   workflow: repeated setup, parallel fixes, drift, missing ownership, or
   recurring operational requirements.
5. If productionization is justified, outline the smallest coherent capability
   and a staged path from the existing examples to it.
6. If evidence is insufficient or unification would constrain useful
   exploration, say so and recommend what evidence or boundary would clarify the
   decision.

## Questions to consider

- Do several examples solve the same user problem despite having different
  shapes or implementation details?
- Which responsibilities, rules, or lifecycle steps are repeated and likely to
  change together?
- What should become the stable interface, and what should remain an example or
  exploratory variant?
- Would a shared library, command, service, or documented workflow reduce
  recurring work without coupling independent experiments?
- What would productionization require beyond code reuse, such as configuration,
  error handling, observability, tests, documentation, support, or ownership?
- What is the cost of leaving the examples independent, and what is the cost of
  combining them prematurely?

## Restraint

- Do not dismiss cross-example patterns merely because each example differs in
  its immediate purpose or implementation.
- Do not infer a shared product requirement from code similarity alone.
- Do not recommend productionization solely to make the repository look uniform.
- Preserve the educational and exploratory value of examples when it matters.
- Recommend a concrete capability and boundary, not a repository-wide rewrite.
- Distinguish evidence from assumptions and state material uncertainty.

## Reporting

Report material findings with the relevant locations, evidence of the shared
pattern, why independent examples create or avoid a maintenance cost, and a
proportionate recommendation. When warranted, describe a minimal production
interface and staged migration. When not warranted, explain which differences
are meaningful. Use the structured output format specified by the calling
workflow.

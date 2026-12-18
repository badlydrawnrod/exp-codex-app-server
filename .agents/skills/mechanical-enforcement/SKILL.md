---
name: mechanical-enforcement
description: Identify and implement proportionate automated safeguards for review findings, recurring defects, architectural constraints, and engineering rules. Use when asked to prevent a problem from recurring or to turn guidance into executable checks.
---

# Protect an agreed property

Use the requested findings or rules, defaulting to relevant current findings
or changes. For advice only, stop at recommendations.

## Check each concern

1. Reproduce or substantiate the problem against the objective and relevant
   requirements. Identify the agreed behaviour to protect. Flag missing
   evidence or unresolved decisions before enforcing anything.
2. Inspect existing protections. If coverage suffices or a reliable check
   would cost more than it saves, explain why and move on.
3. Choose the earliest practical [mechanism](../../../docs/engineering.md#enforce-agreed-conventions-mechanically).
   Prefer existing tools and deterministic feedback. Preserve legitimate
   variation and leave policy changes to the developer.
4. When implementing, integrate the safeguard into a routine check where
   possible. Demonstrate a valid case passing and the original defect or
   representative violation failing.

## Report

For each property, explain the choice, changes, verification and residual
risks. Identify any gap in routine enforcement.

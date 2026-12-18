---
name: prepare-pr
description: Prepare or update a pull request title and description from the actual diff and verification evidence.
---

# Prepare a pull request

1. Inspect the base-to-head diff. Separate this change from inherited or
   unrelated work.
2. Draft a concise title describing the outcome. Use the template below,
   scaling detail to the change.
3. Check every claim against the diff and
   [verification evidence](../../../docs/engineering.md#verification-evidence).
   Correct unsupported claims, including any in an automatically filled title.
4. Return the title and description for review. Preparation alone gives no
   authority to publish or merge.

## Description template

```md
## Summary

Explain the objective, resulting behaviour and any details needed for review.

## Verification

Identify the checked state, checks and results. Include CI links when
available and flag material gaps.
```

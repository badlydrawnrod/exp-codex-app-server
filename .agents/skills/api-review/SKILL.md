---
name: api-review
description: Review existing or proposed APIs for clarity, coherence, usability, misuse resistance, and compatibility. Use when asked to review public or internal interfaces, API designs, or API changes.
---

# Review an API

Review the requested scope, including the entire repository when specified.
Otherwise default to staged, unstaged and relevant untracked changes. If
there is no default scope to review, ask. Report material coverage limits.
Leave files unchanged unless explicitly asked to edit.

## Check from the caller's perspective

1. Identify public or internal consumers and their compatibility needs.
   Compare the [spec](../../../docs/specs/SPEC.md), previous interface and
   real usage. Distinguish commitments from proposed or deferred behaviour.
2. Trace a typical call, a plausible mistake and a failure. Check naming,
   ownership, mutation, lifetime, invalid states, error reporting and recovery.
3. Try composing related operations. Look for inconsistent conventions,
   hidden prerequisites, leaked internals and dependencies the caller must
   understand. Consider plausible changes without designing for hypothetical uses.

## Report

Order actionable concerns by significance. Give the location, a concrete
caller scenario, the consequence and the smallest compatible improvement.
Say if the scope contains no relevant API or no significant concerns.

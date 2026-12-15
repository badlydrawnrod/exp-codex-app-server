# Skills for contributors

Use the relevant workflow for the requested scope. Each link opens the
instructions directly.

| Workflow | Use it to |
| --- | --- |
| [Skeptic](../.agents/skills/skeptic-review/SKILL.md) | Test assumptions before substantial planning or challenge the evidence for a result. |
| [Grug](../.agents/skills/grug-review/SKILL.md) | Identify unnecessary complexity and maintenance costs. |
| [API review](../.agents/skills/api-review/SKILL.md) | Try an interface from a caller's perspective, including composition and failure cases. |
| [Architecture review](../.agents/skills/architect-review/SKILL.md) | Check established responsibilities and dependencies against the [architecture](architecture.md). |
| [Mechanical enforcement](../.agents/skills/mechanical-enforcement/SKILL.md) | Protect an agreed property with a proportionate automated check. |
| [Prepare PR](../.agents/skills/prepare-pr/SKILL.md) | Draft a title and description from the actual diff and verification evidence. |

## Runtime reviewers

The review experiments implement [review lenses](architecture.md#review-vocabulary)
by loading selected skills from
[`hacks/skills/`](../hacks/skills/) by exact path. This is an experimental
layout. In the production CLI, bundled reviewer definitions and skill files
will ship as resources in the installed package and be resolved from that
package, not from the target repository. A target repo's `.agents/skills/`
will not add or replace a bundled reviewer. Workflows under
`.agents/skills/` are for contributors; adding one there does not add a
reviewer to the CLI or web app. See the
[review commands](../README.md#review-a-repository-with-bundled-skills) for
the current experimental runtime selection.

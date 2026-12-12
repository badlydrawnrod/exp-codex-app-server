# Agent instructions

Start with the requested outcome and what would demonstrate success. This is a
collection of Python experiments. Most work starts in `hacks/`. The installed
entry point under `src/` is a placeholder.

When discussing direction, evaluating designs, proposing experiments or
making consequential engineering decisions, read the
[Repository Operating System philosophy](docs/philosophy.md). Use it to
challenge assumptions about what the repository can do for people and agents.
It describes our motivation and grants no authority to implement a proposal.

- **Implement a change.** Start with a comparable component and
  [follow its useful conventions](docs/engineering.md#make-components-predictable).
  Trace the relevant entry point to its callers and tests. Consult the
  [behaviour index](docs/specs/SPEC.md) and the applicable
  [engineering guidance](docs/engineering.md). Use the
  [repository commands](README.md#repository-commands) for setup and checks.
- **Discuss or change a contract.** Follow the
  [specification rules](docs/engineering.md#specifications). Only the developer
  can accept lasting requirements. An experiment can proceed while its design
  is still proposed.
- **Create or resume a plan.** Follow the [plan guide](plans/README.md).
  Check `plans/active/` if present before substantial or overlapping work.
  Apply the [closure rule](plans/README.md#maintain-and-close-the-plan)
  before reporting planned work complete or preparing its final PR.
- **Review or advise.** Check the requested scope against the relevant
  contracts. Use the [skills catalogue](docs/skills.md) for focused reviews.
  Leave the work unchanged unless edits are requested.

Read [architecture](docs/architecture.md) when changing dependencies, shared
review behaviour or repository layout. Keep validated review data usable
independently of live progress and presentation. Check which JSON runner the
consumer uses. Their output shapes differ.

Use [verification evidence](docs/engineering.md#verification-evidence) for
completion claims. For documentation, follow the guidance on
[writing for people and agents](docs/engineering.md#writing-for-people-and-agents).
Clarify the owning document first. Keep this entry point short.

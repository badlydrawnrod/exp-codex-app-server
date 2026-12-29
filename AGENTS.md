# Working in this repository

Production code lives in `src/exp_codex_app_server/`. The installed `review`
command runs reviews and renders saved sessions. In-progress experiments live
in `hacks/`; consult the README for the retained experiments.
Start with the requested outcome and how you could check it. Before substantial or
overlapping work, check `plans/active/` if present.

**Compose tools through saved artifacts.** Before adding a command, name what
it reads, what it writes and what it may change. A consumer should work from
its declared inputs without rerunning an upstream stage or knowing which UI
produced them. Keep prompts, progress and diagnostics off artifact stdout.
A finding is evidence, not permission to edit. See the [command boundaries](docs/architecture.md#command-boundaries)
and check the [behaviour index](docs/specs/SPEC.md) before relying on a
proposed command or format.

| Task | Start here |
| --- | --- |
| Review or advise | Check the requested scope against the [behaviour index](docs/specs/SPEC.md). Choose a [skill](docs/skills.md) if useful. Leave files unchanged unless asked to edit. |
| Discuss direction, design an experiment or make a consequential decision | Read the [Repo OS philosophy](docs/philosophy.md). Separate open questions from [accepted decisions](docs/architecture.md). |
| Change code | Find a [comparable component](docs/architecture.md#shared-review-path). Check [current behaviour](docs/specs/SPEC.md), callers and tests. Follow [local conventions](docs/engineering.md#make-components-predictable). |
| Add or change a contract | [Update the spec](docs/engineering.md#specifications) with [verifiable behaviours](docs/engineering.md#make-behaviour-verifiable) before implementation. Only the developer accepts lasting requirements. |
| Prepare a PR | [Draft from the actual diff and evidence](.agents/skills/prepare-pr/SKILL.md). |
| Write documentation | [Update the owning document](docs/engineering.md#writing-for-people-and-agents). |
| Plan or resume work | Follow the [plan guide](plans/README.md) and [trace acceptance criteria](plans/README.md#trace-acceptance-criteria). Check [closure](plans/README.md#maintain-and-close-the-plan) before claiming completion or preparing the final PR. |
| Consolidate experiments | [Consolidate proven experiments](docs/engineering.md#consolidate-proven-experiments). |

For layout, dependency or shared behaviour changes, check the
[architecture](docs/architecture.md) first. Keep validated results separate
from live events. The installed CLI's JSON session contract is documented in
[docs/specs/cli.md](docs/specs/cli.md).

## Check a change

Run production tests from the repository root. They use pytest under `tests/`,
import production package APIs only, and need no Codex credentials. Experimental
tests in `hacks/` are not the canonical suite.

```bash
uv run --locked pytest tests/
```

See [setup](README.md#repository-commands). Report [what you checked](docs/engineering.md#verification-evidence),
what happened and what remains unverified.

# Review discovery

**Status: Accepted.** The developer approved offline discovery of registered
reviewers and runners. Reviewer IDs are globally unique, the JSON shapes below
include the listed capability fields, and descriptions belong to registered
definitions. Runner configuration and profiles remain separate decisions and
are outside this contract.

## Purpose

Help people and programs discover what reviews they can request and which
runners can execute them. Discovery works without a target checkout,
credentials or a running review service.

## Concepts

A reviewer identifies a review methodology or deterministic check. A runner
executes a compatible reviewer. A runner configuration controls execution
settings such as model and reasoning effort where supported. Changing those
settings does not change the reviewer identity. Reviewer IDs are globally
unique in the registry and are the IDs accepted by reviewer selectors.

Descriptions and capabilities are part of the same registered definitions
used by execution validation. Reviewer descriptions may be populated from
packaged reviewer metadata; runner and option descriptions are declared with
their registered definitions. Discovery must not maintain a separate catalog
that can disagree with execution. Descriptions are concise, human-readable
text and are emitted unchanged in JSON.

For example, `grug` could be compatible with Codex, Claude and Pi. Different
Codex model configurations would still use `grug`. A future `bugprone` check
could be compatible with `clang-tidy` alone. Only Codex is currently
registered. These examples do not imply support for other runners or models.

## Reviewer discovery

```sh
review reviewers
review reviewers --runner codex
review reviewers --format json
review run --help
```

The default listing shows each registered reviewer ID, compatible runners and
a concise description. Include reviewers outside the default review set.
`--runner` selects reviewers compatible with that runner. Help points to
`review reviewers` and stays compact.

JSON output contains a version and a list of reviewer records. Each record
contains `id`, `description`, `compatible_runners`, `required_runner`,
`scope_kinds` and `input_kinds`. `required_runner` is null when no runner is
required. Capability values use the same names as execution validation. Sort
records by ID and list-valued capabilities alphabetically for stable output.
The full set of these capability fields is required in the initial JSON
interface.

```json
{
  "version": 1,
  "reviewers": [
    {
      "id": "skeptic",
      "description": "Questionable assumptions and correctness gaps",
      "compatible_runners": ["codex"],
      "required_runner": null,
      "scope_kinds": ["branch", "branch_changes", "changes", "comparison", "paths", "pull_request", "repository"],
      "input_kinds": ["diff", "paths", "repository"]
    }
  ]
}
```

## Runner discovery

```sh
review runners
review runners --format json
review runners show codex
review runners show codex --format json
```

The default listing shows each registered runner ID and a concise description.
The detail view shows the runner ID, description, compatible reviewer IDs,
supported scope and input kinds, strategies and default strategy, and supported
options with descriptions. Show an absent default strategy explicitly. Describe
options accepted by the runner without exposing configured values or credentials.

The JSON listing contains `version` and `runners`, with each entry containing
`id` and `description`. The JSON detail contains `version` and `runner`, with
the same fields plus `reviewers`, `scope_kinds`, `input_kinds`, `strategies`,
`default_strategy` and `options`. Each option contains `name` and
`description`. Use null for an absent default strategy. Sort IDs and
capability lists alphabetically and options by name. Help points to
`review runners` and shows how to inspect a runner.

Runner discovery describes registered capabilities. It does not check whether
an executable, service, model or credential is available. Live availability,
model enumeration and profile management are outside this proposal.

## Shared behaviour

Descriptions and capabilities come from the registered definitions used for
execution validation. Reviewer and runner compatibility must agree in both
directions, as in preflight. Discovery does not search target repositories or
start runners. Registration does not guarantee runtime availability.

Both listings and the detail command default to human-readable text and accept
`--format text|json`. Successful discovery exits 0, including an empty listing.
Write the selected output to stdout. Unknown IDs, unsupported formats and
missing required arguments produce a diagnostic on stderr, exit 2 and write
no discovery output to stdout.

## Acceptance criteria

| ID | Situation | Expected outcome |
| --- | --- | --- |
| DISC-01 | Run `review reviewers` outside a repository | Exit 0 and list all registered reviewers with IDs, descriptions and compatible runners. Start no runner. |
| DISC-02 | Run `review reviewers --runner ID` with a registered runner ID | List only compatible reviewers. Exit 0 even if none match. |
| DISC-03 | Supply an unknown runner or unsupported format | Exit 2 with a diagnostic on stderr and no discovery output on stdout. |
| DISC-04 | Request reviewer JSON | Emit versioned JSON with the documented fields and stable ordering. Apply the same filter as for text. |
| DISC-05 | A reviewer supports several runners | List the reviewer once with all compatible runners and its required runner, if any. |
| DISC-06 | Inspect `review run --help` | Show how to find reviewer and runner IDs. |
| DISC-07 | A target contains a skill with the same name as a registered reviewer | Discovery remains unchanged. |
| DISC-08 | Run `review runners` outside a repository | Exit 0 and list registered runner IDs and descriptions without starting or probing runners. |
| DISC-09 | Run `review runners show ID` for a registered runner | Show its capabilities, options and compatible reviewers as documented. |
| DISC-10 | Run `review runners show ID` for an unknown runner | Exit 2 with a diagnostic on stderr and no discovery output on stdout. |
| DISC-11 | Request runner listing or detail JSON | Emit the documented versioned shape with stable ordering. |
| DISC-12 | Inspect `review runners --help` | Show how to inspect a runner. |

## Deferred decisions

- Runner configurations and profiles, including selection and recording of
  repeated executions of one reviewer with different settings, are deferred
  to a separate contract. This discovery interface reports runner capability
  declarations only and never exposes configured values or credentials.

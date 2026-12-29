# Review discovery

**Status: Accepted.** The developer approved offline discovery of registered
reviewers and runners. Reviewer IDs are globally unique, the JSON shapes below
include the listed capability fields, and descriptions belong to registered
definitions. Every runner option accepted by execution is discoverable from
the CLI with its value shape and default. Runner configuration and profiles
remain separate decisions and are outside this contract.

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

The default text listing shows each registered reviewer ID and a short summary
from its definition (or its description if no summary is registered). Include
reviewers outside the default review set. When every listed reviewer has the
same nonempty runner set, show that set once in the heading; otherwise show
compatibility per reviewer. Show any required runner on the relevant row.
End a nonempty listing with an example of using a listed reviewer ID.
`--runner` selects reviewers compatible with that runner. `review reviewers
--help` explains offline discovery and shows examples before the flags.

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
supported scope and input kinds, strategies and default strategy, and every
option accepted by the runner. For each option, show its name, description,
value type, value constraints, default and whether it may be repeated. Show an
absent default strategy and an option with no default explicitly. Show the
`--option [RUNNER:]NAME=VALUE` syntax and explain how the runner qualification
applies. Describe registered defaults, not user-specific configured values or
credentials.

The JSON listing contains `version` and `runners`, with each entry containing
`id` and `description`. The JSON detail contains `version` and `runner`, with
the same fields plus `reviewers`, `scope_kinds`, `input_kinds`, `strategies`,
`default_strategy` and `options`. Each option contains:

- `name` and `description`;
- `value_type`, a stable type name such as `string`;
- `value_description`, a concise human-readable description of valid values;
- `choices`, a sorted list of accepted literal values, or an empty list when
  valid values are not a finite enumerated set;
- `default`, the registered default value, or null when the option has no
  default;
- `repeatable`, whether the option may be supplied more than once.

Discovery metadata is registered alongside each runner option's validation
and is generated from that same definition. An option cannot be accepted by
preflight while being absent from discovery, or advertise constraints that
disagree with validation. If values depend on live external availability,
discovery describes the declared input shape and does not probe or claim that
the value is available. Use null for an absent default strategy. Sort IDs and
capability lists alphabetically, choices alphabetically and options by name.
Help points to `review runners` and shows how to inspect a runner.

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
| DISC-09 | Run `review runners show ID` for a registered runner | Show its capabilities, every accepted option's name, description, value type, value constraints, default and repeatability, plus the `--option` syntax and compatible reviewers. |
| DISC-10 | Run `review runners show ID` for an unknown runner | Exit 2 with a diagnostic on stderr and no discovery output on stdout. |
| DISC-11 | Request runner listing or detail JSON | Emit the documented versioned shape with stable ordering. |
| DISC-12 | Inspect `review runners --help` | Show how to inspect a runner. |
| DISC-13 | A runner option is accepted by execution preflight | The runner detail text and JSON include that option and its registered value metadata. |
| DISC-14 | Request runner detail JSON with options having finite and open-ended values, defaults and repeatability differences | Emit all documented metadata with stable ordering; use an empty `choices` list for non-enumerated values and null for no default. |
| DISC-15 | A Codex runner detail is requested | Show `model` as a non-empty string with its default, and `effort` with its default and supported declared choices. Do not claim a model-specific effort or model ID is available at runtime. |
| DISC-16 | List reviewers in text with shared or differing runner sets | Show the shared nonempty runner set once if all sets match; otherwise preserve each reviewer's compatibility on its row. Show any required runner and give an invocation example for a listed ID. Keep JSON descriptions and fields unchanged. |
| DISC-17 | Inspect `review reviewers --help` | Explain offline reviewer discovery and show command examples before the flag reference. |

## Deferred decisions

- Runner configurations and profiles, including selection and recording of
  repeated executions of one reviewer with different settings, are deferred
  to a separate contract. This discovery interface reports runner capability
  declarations only and never exposes configured values or credentials.

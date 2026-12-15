# Review CLI

**Status: Proposed.** The CLI should make review output usable by people and
other programs. This records the requested JSON, Markdown and HTML outputs;
it does not authorize implementation. The executable name and artifact schema
remain open.

## Run once, use later

The CLI has two responsibilities:

| Command | Responsibility |
| --- | --- |
| `review run TARGET --reviewer REVIEWER [OPTIONS]` | Run the requested review and write its selected output to stdout. Progress and diagnostics go to stderr. |
| `review render INPUT --format FORMAT [OPTIONS]` | Validate a saved artifact and write a Markdown or HTML report to stdout without invoking a review runner. `INPUT` may be a file or `-` for stdin. |

The supported options are described below.

The CLI is primarily for reviewing a local repository selected by the caller.
`TARGET` names the repository to inspect; it may be a different checkout from
the one containing or installing the CLI. Resolve a relative `TARGET` from
the process's current working directory; `.` means that directory. The CLI
does not infer the review target from its installation location. The
distribution and executable names remain open.

Examples, using `review` as a placeholder executable name:

```sh
review run ./repository --reviewer grug
review run ./repository --reviewer grug --reviewer skeptic \
  --runner codex --strategy codex:independent > review.json
review run ./repository --reviewer grug --reviewer skeptic \
  --runner codex --strategy codex:independent --format markdown > review.md
review run ./repository --reviewer grug --reviewer skeptic \
  --runner codex --strategy codex:independent --format html > review.html
review run ./repository --reviewer pyproject > pyproject-review.json
review run ./repository --reviewer grug --path src/ --path docs/architecture.md
review run ./repository --reviewer grug --changes
review run ./repository --reviewer grug --branch
review run ./repository --reviewer grug --branch --base main
review run ./repository --reviewer grug --branch --changes
review run ./repository --reviewer grug --base main --head feature
review run ./repository --reviewer grug --pr 42
uvx --from REVIEW_DISTRIBUTION REVIEW_EXECUTABLE run /work/other-repo --reviewer grug
review run ./repository --reviewer grug --runner codex \
  --option codex:guidance="Focus on public API risks" \
  --format markdown --severity high > high-findings.md
review run ./repository --reviewer clang-tidy:bugprone --reviewer clang-tidy:performance \
  --reviewer codex:grug --reviewer codex:architect \
  --strategy clang-tidy:independent --strategy codex:joint \
  --option clang-tidy:checks="bugprone-*" \
  --option codex:guidance="Focus on memory safety" > mixed-review.json
review render review.json --format markdown --severity high > review.md
review render review.json --format html > review.html
```

The `uvx` example uses placeholders for the not-yet-selected distribution and
executable names. It shows that the CLI can be launched ephemerally and
directed at a separate local checkout.

`run` defaults to JSON. With `--format markdown` or `--format html`, it renders
the just-completed review directly through the same report path used by
`render`. It writes only the selected format; choosing a report does not also
write JSON. JSON remains available when requested and can be retained or
passed to another tool, then rendered later without Codex. During `run`, the
CLI captures source excerpts and known source identity into the artifact.
`render` uses those saved excerpts and does not read source paths from the
artifact or access the filesystem for source context.

`run` accepts a repository target, a review scope, one or more reviewers,
runner options and optional report filters. The target is positional. With no
scope selector, the scope is the whole target repository. `--path PATH` may be
repeated to limit the scope to the named files and directories. Paths are
relative to the target and use `/` separators; repeated paths include all
named files and directories. Reject absolute paths, drive or UNC prefixes,
backslashes, and empty, `.` or `..` components. Resolve each path and ensure
it remains within the target, including symlink targets.

Scope selectors are:

| Selector | Meaning |
| --- | --- |
| No selector | Review the whole repository at the current working tree. |
| `--path PATH` | Limit findings to the selected files and directories. By itself, review their current working-tree content; with another scope selector, narrow that scope to those paths. |
| `--changes` | Review the diff from `HEAD` to the current working tree, including staged, unstaged and relevant untracked changes. |
| `--branch` | Review committed changes from the merge base of the current branch and the repository's configured default branch to the current branch's `HEAD`. Excludes local uncommitted changes. `--base REF` overrides the default branch. |
| `--branch --changes` | Review the diff from the merge base of the current branch and the repository's configured default branch to the current working tree. This includes committed branch changes plus staged, unstaged and relevant untracked changes. |
| `--base REF --head REF` | Review committed changes from the merge base of the base ref and head ref to the head ref. Both refs are required. |
| `--pr PR` | Review changes from the merge base of the pull request's base and head to its head, using refs resolved from the configured hosting provider. |

For change scopes, the runner receives the selected diff and may inspect the
complete target repository at the scope's selected head source for context.
For current-working-tree scopes, that context is the working tree; for
committed branch, explicit-ref and PR reviews, it is the selected head ref.
`--path` filters which paths are in scope for findings; it does not prevent
reading other target files for context. Findings must be relevant to the
requested scope: for change scopes, address the selected changes; for path-only
scopes, concern the selected paths. They may cite unchanged lines or other
files that explain the issue. Do not report unrelated pre-existing issues.

Each reviewer declares which scope kinds and input kinds it can assess. Before
starting any run, reject a request when a selected reviewer or its runner is
known not to support the requested scope. This check is about the kind of
scope; it does not require that every supported reviewer have matching input
in every request. For example, a supported TOML check may have no applicable
input when a change scope contains no TOML changes. Record that reviewer as
not applicable, distinct from a successful review of applicable TOML that
returns zero findings. Keep applicability per requested reviewer in session
coverage, including when several reviewers share a joint run. A reviewer with
no applicable input is not a runner failure and does not by itself make the
command exit nonzero.

The CLI does not lock or snapshot a working tree while a review runs. The user
accepts that files may change while the runner is reading them and that findings
or captured excerpts may be stale by the time the review finishes. This is the
same risk as reading a file and then editing it while its earlier contents
remain visible. Record source identity when known; do not claim that a captured
excerpt is the exact text the runner read unless that is established.

`--changes`, `--branch`, an explicit `--base`/`--head` comparison and `--pr`
select different source scopes and cannot otherwise be combined. `--path` can
narrow any of them. `--changes` may be combined with `--branch` as shown above.
If a default branch, ref, or pull request cannot be resolved, fail before
starting review runs with a diagnostic suggesting an explicit selector; do
not silently broaden the scope to the whole repository. The configured
hosting provider and default branch are determined from repository
configuration. The request and the resolved refs, provider and PR identity
are recorded in the session so consumers can tell what was examined.

A reviewer defines what to examine and how to examine it. A review runner
executes a reviewer using an appropriate mechanism. A reviewer may require a
runner or declare which runners are compatible with it. `--reviewer` may be
repeated; its order is the request order. A reviewer may be named on its own,
such as `grug`, or qualified as `RUNNER:REVIEWER`, such as
`clang-tidy:bugprone`. The qualified form selects both the runner and the
reviewer; `clang-tidy:bugprone` means the `bugprone` reviewer executed by the
`clang-tidy` runner.

The Codex runner's bundled reviewer definitions and skill files are supplied
by the installed CLI package and discovered from package-owned resources.
Resolve a bundled reviewer there, never by searching the target repository.
A skill with the same name in the target cannot add, replace or shadow the
packaged reviewer. The target supplies review input and source context, not
the CLI's bundled reviewer definitions. Any future support for external
reviewer skill sources requires an explicit option and recorded source.

Treat a reviewer and runner as compatible only when the runner supports that
reviewer and the reviewer permits that runner (or requires it).
`--runner` explicitly selects one runner for every requested reviewer. Any
qualified reviewer must name that same runner; a mismatch makes the
invocation invalid. If `--runner` is omitted, use the runner in each qualified
reviewer selector. For an unqualified reviewer, use its required runner when
declared, otherwise use the configured default compatible runner. Fail before
starting runs if any reviewer has no resolvable compatible runner. This lets
one request use reviewers with different runners by qualifying them
individually.

Resolve each reviewer to a runner, then group reviewers by runner. Each group
has its own strategy. `--strategy RUNNER:STRATEGY` may be repeated to select a
strategy for a runner group. An explicit strategy overrides that runner's
configured default. If no strategy is explicit, use the runner's configured
default. Fail before starting runs if the runner has no default or does not
support the selected strategy. Do not silently substitute another strategy.
Reject duplicate strategy assignments for one runner and assignments for
runners that have no selected reviewers.

The strategy determines how the reviewers in each runner group are assigned
to runs and executions:

| Strategy | Runs and runner execution | Outcomes |
| --- | --- | --- |
| `independent` | One run and a separate runner execution context per applicable reviewer in the group. Runs may execute concurrently. | Record reviewers with no applicable input as not applicable without starting a run for them. Attempt every applicable run even if another fails. Preserve reviewer request order in the session even if runs finish in a different order. |
| `sequential` | One run per applicable reviewer in request order within the group. Reuse a shared execution context when the runner supports it. | Record reviewers with no applicable input as not applicable and continue. Stop after the first failed run in the group; do not start later applicable runs in that group. Preserve earlier results, the failure and the full ordered request so unattempted reviewers remain visible. |
| `joint` | One run applies all applicable reviewers in the group together through that group's runner. | Record reviewers with no applicable input as not applicable in session coverage. Record one run outcome for the reviewers that ran. Attribute findings when the runner reports attribution; do not imply independent per-reviewer outcomes. If none apply, do not start a runner execution. |

Each runner group has its own run outcomes. A failure in one group does not
prevent other groups from running. Preserve the original reviewer request
order in the session, regardless of group execution order.

Validate reviewer IDs, reviewer and runner scope support, runner compatibility
and strategy requirements before starting any run. A review runner is an
execution mechanism, not a review definition; a strategy controls grouping,
order and failure behavior within one runner group, not which reviewers were
requested.

`--option OPTION` may be repeated. An option is written as `NAME=VALUE` for
an unqualified option or `RUNNER:NAME=VALUE` for an option scoped to one
runner; split at the first `=` so the value may contain `=`. An unqualified
option applies to every selected runner; fail before
starting runs if any selected runner does not support it. A runner-qualified
option applies only to that runner's group. Reject options naming an
unselected runner, unknown options and invalid values before starting runs.
For example, Codex guidance is supplied as
`--option codex:guidance="Focus on public API risks"`; a clang-tidy check
selection can be supplied as `--option clang-tidy:checks="bugprone-*"`.
Runner option names and values are interpreted by the named runner.

The session records the target and requested scope, including paths, branch
or PR selector, plus the resolved base/head refs or PR identity when
applicable. It also records the ordered reviewer request, resolved runner for
each reviewer, strategy for each runner group, runner options and any shared
execution context.
Findings from different runs remain separate and attributed; the command does
not silently merge or deduplicate them. Even for one run, the session is
complete; extracting a bare result is an explicit consumer choice that loses
the request and other run outcomes.
A valid result with zero findings is successful.

## Output formats

`run` constructs the full review session before producing its selected
output. JSON is the versioned interchange artifact. Markdown and HTML are
deterministic presentations of that same session, not separate review runs.
`render` accepts the saved JSON artifact and uses the same Markdown and HTML
renderers. Exact severity filters apply the same way to direct and offline
Markdown or HTML rendering. JSON always contains the full session and is not
filtered by `--severity`.

### JSON

When JSON is selected, the artifact is self-describing and versioned, and
preserves enough context to understand what was requested, which runs
completed or failed, and what each successful run returned. It includes the
review target, requested scope and its resolved source references, and finding
locations. Each location includes a bounded source
excerpt when its source can be read, plus the identity of the captured source
when known. Record whether that source is known to match what the runner
examined. Keep the excerpt and identity with that location and run. Mark
unknown identity explicitly. A digest can check supplied bytes but cannot
retrieve them; record a retrievable reference such as a Git revision or blob
when available.

Keep findings, attribution, summaries, request, coverage and run outcomes in
the artifact. Do not put progress messages or presentation markup in JSON.
Run failures belong in the artifact. Invalid CLI input or a failure before a
review can be recorded produces a diagnostic on stderr and no result.

The exact field names and compatibility policy, plus cancellation
representation, remain open. Experimental artifact identifiers and finding
references are not yet stable contracts.

## Capturing and rendering excerpts

Finding paths in the artifact are canonical, review-root-relative paths using
`/` separators; they are never absolute. During `run`, capture the cited lines
and a few surrounding lines (three before and after by default) from the
source identified for that location's side. Keep the excerpt's first and last
line numbers with its text. Do not substitute the current working tree when
the location refers to another source, such as an unavailable base revision.
When the exact reviewed bytes are unknown, an excerpt may still capture useful
context from the unambiguous source for that side; mark its identity and
relationship to the reviewed bytes accordingly. If the source for that side
is ambiguous or cannot be read, preserve the location and mark the excerpt
unavailable.

For capture, reject absolute paths, drive or UNC prefixes, backslashes, and
paths with empty, `.` or `..` components. Resolve the candidate and confirm
that the resolved file remains within the review target before reading it.
This check includes symlink targets: a symlink may resolve within the target,
but one that resolves outside it produces no excerpt. Missing, unreadable or
non-regular files also produce no excerpt. The recorded target describes the
request; it does not authorize later filesystem access by `render`.

Render Markdown and HTML from the saved artifact, using the same excerpt for
direct output from `run` and offline `render`. Label excerpts as captured
source context. A captured excerpt does not prove the runner examined those
exact bytes unless that is established. If the source or cited lines are
unavailable, show the location and its source status without code.

Render Markdown excerpts as fenced code blocks. Choose a fence longer than
any backtick run in the excerpt so source text cannot terminate its own block.

HTML reports are complete, navigable documents that work as a local file
without a server, network access or external assets. Provide links from a
contents list to runs and findings, and links back to the overview. Preserve
the same coverage, attribution and source context as Markdown.

Syntax-highlight excerpts with Pygments. Choose a lexer from the known source
filename where possible and use plain text when the language is unknown. Embed
the required CSS in the document. Escape review text and source text; do not
treat either as HTML or executable content.

## Filtering and outcomes

`--severity SEVERITY` selects findings with that exact severity when producing
Markdown or HTML with either `run` or `render`. It is invalid with JSON output.
Filtering affects findings only; keep reviewer coverage, run outcomes, failures,
original summaries and original finding counts visible. Distinguish a successful
empty result, a reviewer with no applicable input, a filter with no matches and
an incomplete or failed review. Rendering a valid partial or failed artifact
succeeds as a rendering operation; consumers inspect the saved review status to
assess coverage. Severity values are those recorded by the finding schema.

Proposed exit behavior:

| Command outcome | Exit | Output |
| --- | ---: | --- |
| `run` completed | 0 | Selected format: JSON artifact, Markdown or HTML |
| `run` partial or failed | 1 | Selected format includes outcomes and failures |
| Invalid invocation or failure before a review can be recorded | nonzero | Diagnostic on stderr; no result |
| `render` has unreadable input or an invalid artifact | nonzero | Diagnostic on stderr; no report |
| `render` successfully renders a valid artifact, including partial or failed review | 0 | The requested complete report |

Stopping `run` stops the process as it would any small CLI utility. No saved
cancelled-run outcome is required, and an interrupted invocation may not
produce a complete result.

Before implementation, settle the artifact version policy. Source capture
must remain scoped to the review target and run, as in the
[source identity guidance](../architecture.md#identifying-the-reviewed-source).

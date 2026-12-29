# Review CLI

**Status: Accepted.** The CLI makes review output usable by people and other
programs.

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
distribution is `exp-codex-app-server`, matching the existing Python project
distribution. Its installed executable is `review`, with `run` and `render`
subcommands. Invoke it with `uvx --from exp-codex-app-server review ...`.

Examples:

```sh
review run ./repository --reviewer grug
review run ./repository --reviewer grug --reviewer skeptic \
  --runner codex --strategy codex:independent > review.json
review run ./repository --reviewer grug --reviewer skeptic \
  --runner codex --strategy codex:independent --format markdown > review.md
review run ./repository --reviewer grug --reviewer skeptic \
  --runner codex --strategy codex:independent --format html > review.html
review run ./repository --reviewer grug --path src --path docs/architecture.md
review run ./repository --reviewer grug --changes
review run ./repository --reviewer grug --branch
review run ./repository --reviewer grug --branch --base main
review run ./repository --reviewer grug --branch --changes
review run ./repository --reviewer grug --base main --head feature
review run ./repository --reviewer grug --pr 42
uvx --from exp-codex-app-server review run /work/other-repo --reviewer grug
review run ./repository --reviewer grug --runner codex \
  --option codex:guidance="Focus on public API risks" \
  --format markdown --severity high > high-findings.md
review render review.json --format markdown --severity high > review.md
review render review.json --format html > review.html
```

The following illustrates a possible mixed-runner invocation. The bundled
CLI currently provides Codex reviewers; `clang-tidy` requires a future
runner integration.

```sh
review run ./repository --reviewer clang-tidy:bugprone --reviewer clang-tidy:performance \
  --reviewer codex:grug --reviewer codex:skeptic \
  --strategy clang-tidy:independent --strategy codex:joint \
  --option clang-tidy:checks="bugprone-*" \
  --option codex:guidance="Focus on memory safety" > mixed-review.json
```

The `uvx` example shows that the CLI can be launched ephemerally and directed
at a separate local checkout.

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
GitHub is the initial pull-request provider. The GitHub repository is selected
from the target checkout's `origin` remote; the URL must identify a GitHub
repository. Use the installed `gh` CLI and its authenticated GitHub API
connection to resolve repository metadata and PRs. Resolve the default branch
from the repository's current GitHub metadata, and resolve a PR's base and
head commit OIDs and identity from that PR's GitHub record. Make the selected
commits available to Git diff and source-context operations without changing
the target checkout's branch or working files. If `origin` is absent, does not
identify GitHub, `gh` is unavailable or cannot access the repository, or a
required commit cannot be resolved, fail before starting review runs. Do not
silently fall back to a local tracking branch or another provider. Additional
providers and remote-selection configuration require a later contract change.

If a default branch, ref, or pull request cannot be resolved, fail before
starting review runs with a diagnostic suggesting an explicit selector; do
not silently broaden the scope to the whole repository. The request and the
resolved refs, provider and PR identity are recorded in the session so
consumers can tell what was examined.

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
Codex model and effort can be selected with `--option codex:model=MODEL` and
`--option codex:effort=EFFORT`.
Runner option names and values are interpreted by the named runner.
Discover registered option names, value constraints and defaults with
`review runners show RUNNER` (see the [review discovery contract](review-discovery.md)).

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

The JSON artifact identifies itself with `format: "exp-codex-review-session"`
and `schema_version: 1`. Schema version is an integer major version. Within a
major version, fields may be added when they are optional and do not change
existing field meanings; consumers ignore unknown fields. Removing or
renaming a field, changing its meaning or type, or adding a required field
requires a new major schema version. Renderers reject unrecognized major
versions with a diagnostic. Experimental artifact identifiers and finding
references are not stable contracts. How cancellation is represented remains
open because an interrupted CLI invocation does not need to save an outcome.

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
When the source filename identifies a known language, include a Markdown fence
info string for that language so Markdown viewers can apply syntax highlighting.
Leave the info string empty when the language is unknown.

HTML reports are complete, navigable documents that work as a local file
without a server, network access or external assets. Provide links from a
contents list to runs and findings, and links back to the overview. Preserve
the same coverage, attribution and source context as Markdown.

Syntax-highlight excerpts with Pygments. Choose a lexer from the known source
filename where possible and use plain text when the language is unknown.
Preserve source whitespace and line breaks in code blocks. Use a readable
foreground and background for both highlighted and plain code. Render
single-backtick spans in finding prose as inline code. Embed the required CSS
in the document. Escape review text and source text; do not treat either as
HTML or executable content.

## Filtering and outcomes

`--severity SEVERITY` selects findings with that exact severity when producing
Markdown or HTML with either `run` or `render`. It is invalid with JSON output.
Filtering affects findings only; keep reviewer coverage, run outcomes, failures,
original summaries and original finding counts visible. Distinguish a successful
empty result, a reviewer with no applicable input, a filter with no matches and
an incomplete or failed review. Rendering a valid partial or failed artifact
succeeds as a rendering operation; consumers inspect the saved review status to
assess coverage. Severity values are those recorded by the finding schema.

Exit behavior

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

Source capture must remain scoped to the review target and run, as in the
[source identity guidance](../architecture.md#identifying-the-reviewed-source).

## Interactive progress display

**Status: Accepted.** This behavior makes long-running `run` commands easier
to follow without repeatedly appending progress messages to an interactive
terminal. Progress remains on stderr and never changes the selected report on
stdout or the saved session artifact.

Choose the display based on whether stderr is an interactive terminal:

| stderr destination | Display |
| --- | --- |
| Interactive terminal | Use ANSI in-place updates. Show one updating status line while one run is active. When multiple runs are active concurrently, show a fixed dashboard with one row per run. |
| Redirected, piped or otherwise non-interactive | Do not write ANSI escape sequences or carriage-return redraws. Emit plain milestone lines when work starts and as runs finish. |

Use restrained ANSI colour for the interactive display: cyan for active
indicators, green for successful completion and red for failure or
interruption. Keep the surrounding text in the terminal's default colour.
Disable colour when `NO_COLOR` is present, while retaining in-place redraws
when stderr is interactive. Non-interactive output never contains colour codes.

The interactive status shows the active reviewer or reviewers, a concise
current phase when available, and elapsed time. The dashboard also shows each
run's state and the count of finished runs, including failed runs. Keep the
display factual: do not show a percentage or estimated completion time.
Refresh the display every 80 ms while work is active, matching Pi's spinner
cadence, and
update immediately when a run starts, changes phase, or finishes. Keep redraws
within the existing display area so progress does not append a new line for
each activity event.

For example, concurrent runs can appear as:

```text
Review · 1/3 finished · 00:48
✓ grug       complete · 00:14
⠋ skeptic    reviewing · 00:48
⠋ nasreddin  reviewing · 00:48
```

The non-interactive form is plain and sparse:

```text
review: starting review (3 runs planned)
review: grug completed (14s)
review: skeptic completed (52s)
review: nasreddin failed (52s)
```

Preserve a readable final state when a run or dashboard ends, and terminate
the display with a newline. If stderr is redirected, do not emit periodic
heartbeat lines. Existing diagnostics and run outcomes retain their current
behavior.

## Behavioural acceptance criteria

These checks describe observable outcomes for the contract above.
Use controlled runners and temporary Git repositories where possible. A check
can cover several IDs, but verification should account for each ID and record
any gaps. The IDs identify behaviours independently of test names or internal
types.

### Target and scope

| ID | Given / when | Then |
| --- | --- | --- |
| SCOPE-01 | From a directory outside the CLI checkout, run against a relative target or `.` | Resolve the target from the process working directory. Review the selected checkout and record it in the session. |
| SCOPE-02 | Run without a scope selector | Review current working-tree content across the target. With repeated `--path` values alone, limit findings to the union of those paths. |
| SCOPE-03 | Add paths to a change scope | Narrow findings to those paths while allowing the runner to inspect other files for context. Supply the selected diff and head source. |
| SCOPE-04 | Supply a `--path` value that is absolute, drive-prefixed, UNC, contains a backslash or an empty, `.` or `..` component, or resolves outside the target | Reject the selection before starting a runner. |
| SCOPE-05 | The working tree contains staged, unstaged and relevant untracked changes; run with `--changes` | Review the diff from HEAD to the working tree, including all three kinds of change. Use the working tree for head context. |
| SCOPE-06 | The branch has committed changes and the working tree has local changes; run with `--branch` | Review the merge-base-to-HEAD diff against the configured default branch. Exclude local changes and use HEAD for head context. With `--base REF`, use that ref instead of the default. |
| SCOPE-07 | Run with `--branch --changes` | Review the diff from the merge base to the working tree, including committed branch changes and local changes. |
| SCOPE-08 | Run with `--base BASE --head HEAD` while local files differ from HEAD | Review the merge-base-to-head diff and use the selected head ref for context. Record the resolved refs. |
| SCOPE-09 | Run with a PR whose base and head resolve through the configured provider | Review the merge-base-to-head diff using the selected head source. Record the provider, PR identity and resolved refs. |
| SCOPE-10 | Combine incompatible selectors, omit one of the explicit base/head pair, or fail to resolve a required default branch, ref or PR | Fail before any runner starts. Emit a diagnostic on stderr and no result. For resolution failures, suggest an explicit selector. Do not broaden the scope. |

### Preflight and reviewer selection

| ID | Given / when | Then |
| --- | --- | --- |
| PREF-01 | Request multiple reviewers in a known order, using qualified and unqualified selectors | Resolve each compatible runner using the selector, required runner or configured default as specified above. Preserve request order in the session. |
| PREF-02 | Supply `--runner` and a qualified reviewer naming a different runner, an unknown reviewer, or a reviewer with no compatible runner | Reject the request before starting any runner. Compatibility requires agreement from both reviewer and runner. |
| PREF-03 | A selected reviewer or runner does not support the requested scope kind | Reject the request before execution, even if another reviewer supports it. |
| PREF-04 | A supported reviewer has no matching input in the selected scope | Record that reviewer as not applicable. Do not start work for that reviewer or count it as a failure or a successful empty review. |
| PREF-05 | A target contains a skill with the same name as a bundled Codex reviewer, or lacks local skills entirely | Resolve the bundled reviewer from the installed package in both cases. Target skills cannot add or shadow bundled reviewers. |
| PREF-06 | Select a strategy explicitly or rely on a configured default | Use the selected strategy for that runner group. Reject duplicate assignments, unselected runners, unsupported strategies or a missing required default before execution. |
| PREF-07 | Supply an unqualified option, a runner-qualified option, or a value containing `=` | Apply an unqualified option to every selected runner and a qualified option only to its group. Split at the first `=`. Reject unknown options, invalid values, unselected runners or unsupported options before execution. |

### Execution and coverage

| ID | Given / when | Then |
| --- | --- | --- |
| RUN-01 | Independent reviewers include a failing run and another applicable reviewer | Attempt both in separate execution contexts. Preserve request order even if completion order differs. |
| RUN-02 | Sequential reviewers include a not-applicable reviewer followed by an applicable one | Record the first as not applicable and continue to the next. Reuse the execution context when supported. |
| RUN-03 | A sequential run fails before a later applicable reviewer | Do not start the later run. Preserve earlier results, the failure and the ordered request so unattempted reviewers remain visible. |
| RUN-04 | A joint group contains applicable and not-applicable reviewers | Start one run for only the applicable reviewers. Record the others as not applicable. Retain the joint outcome and reported finding attribution without implying independent outcomes. |
| RUN-05 | No reviewers in a group have applicable input | Start no runner execution for that group. Record applicability and do not make the command fail solely for this reason. |
| RUN-06 | One runner group fails while another has applicable work | Continue the other group. Preserve each group's outcomes, strategy, options and any shared execution context. |
| RUN-07 | A successful run returns zero findings, or multiple runs report similar findings | Treat the empty result as successful. Keep findings from different runs separate and attributed. Record the full session even for a single run. |

### Saved evidence and reports

| ID | Given / when | Then |
| --- | --- | --- |
| ART-01 | Produce JSON from a completed, partial or failed review with recorded outcomes | Emit a versioned, self-describing session containing the target, requested and resolved scope, ordered reviewers, runners, strategies, options, coverage, run outcomes, summaries, findings and attribution. Include run failures. Exclude progress and presentation markup. |
| ART-02 | A finding cites lines in an identifiable source on its location side | Capture the cited lines with up to three surrounding lines on each side by default. Store the excerpt's first and last line numbers, text, known source identity and whether it is known to match the reviewed bytes with that location and run. Record a retrievable revision or blob when available. |
| ART-03 | The exact bytes read by the runner are unknown or working files change during review | Mark the relationship to reviewed bytes as unknown unless established. Context may be captured from the unambiguous source for that side. Do not claim an exact match without evidence. |
| ART-04 | The location source is ambiguous, unavailable or unreadable, or cited lines cannot be obtained | Preserve the location and mark context unavailable. Never substitute working-tree content for an unavailable base or other source. Mark unknown identity explicitly. |
| ART-05 | A finding path is absolute, has a drive or UNC prefix, backslash, empty, `.` or `..` component, or resolves outside the target through a symlink | Do not read it for an excerpt. An in-target symlink may be read if it resolves to a regular, readable file. Missing or non-regular files yield no excerpt. |
| ART-06 | A run result names a reviewer outside that run, or a run outcome disagrees with reviewer coverage | Reject a saved session whose summaries or finding attributions name reviewers outside their run, whose run reviewer or runner does not match requested reviewer coverage, or whose coverage status disagrees with its outcome. During `run`, record an invalid runner result as a failed outcome and continue other runs. Empty finding attribution remains valid for a joint run. |
| REP-01 | Render a saved artifact after removing or changing the source checkout, with no runner available | Render from the artifact alone. Do not invoke a runner or access source paths. File and stdin inputs produce the same report for the same artifact. |
| REP-02 | Render the same session directly with `run` and offline with `render` | Produce deterministic output for each format using the same captured context, coverage and attribution. Label excerpts as captured source context. Show location and source status without code when unavailable. |
| REP-03 | A Markdown excerpt contains backtick runs | Use a fence longer than any backtick run in the excerpt so its content stays inside the code block. |
| REP-04 | An HTML report contains source or review text with HTML or script syntax | Escape the text. Produce a complete standalone document with embedded CSS, links from the contents to runs and findings, and links back to the overview. Highlight with Pygments where a lexer is known and use plain text otherwise. |
| REP-05 | Apply an exact severity filter to Markdown or HTML, including a filter with no matches | Show only matching findings. Retain original counts, summaries, coverage, outcomes and failures. Distinguish no matches from an empty success, not-applicable reviewers and incomplete reviews. |

### Command outcomes

| ID | Given / when | Then |
| --- | --- | --- |
| CLI-01 | Run without a format, or select Markdown or HTML | Write only the selected format to stdout, defaulting to JSON. Send progress and diagnostics to stderr. Report formats do not also write JSON. |
| CLI-02 | Request a severity filter with JSON output (explicit or default) | Reject the invocation before starting a runner and suggest Markdown or HTML. JSON output without a filter contains the full session. |
| CLI-03 | A run completes, or records a partial or failed session | Return 0 for completion and 1 for partial or failed sessions. Emit the selected format in either case. No applicable reviewers alone does not cause failure. |
| CLI-04 | The invocation is invalid or fails before a review can be recorded | Return nonzero, write a diagnostic to stderr and emit no result. |
| CLI-05 | Render unreadable input or an invalid artifact | Return nonzero with a diagnostic on stderr and no report. Rendering a valid artifact, including a partial or failed session, returns 0. |
| CLI-06 | Interrupt `run` | Stop the process. A complete artifact or saved cancelled-run outcome is not required. |
| CLI-07 | Run one applicable review with stderr connected to an interactive terminal | Display one status line in place with the active reviewer, a phase when available and elapsed time. Use restrained status colour unless `NO_COLOR` is present. Refresh it while the run is active and on meaningful state changes. Leave a readable final state ending with a newline. |
| CLI-08 | Run multiple reviews concurrently with stderr connected to an interactive terminal | Display a fixed dashboard with one row per run, each run's current state and a finished-run count that includes failed runs. Use restrained status colour unless `NO_COLOR` is present. Update it in place without appending progress lines while work is active. Leave a readable final dashboard ending with a newline. |
| CLI-09 | Run with stderr redirected or piped | Emit plain start and per-run completion or failure milestones. Emit no ANSI escape sequences, carriage-return redraws or periodic heartbeat lines. |
| CLI-10 | Progress is displayed by `run` in any format | Keep all progress on stderr. Write only the selected JSON, Markdown or HTML result to stdout, and exclude progress display data from the session artifact. |
| CLI-11 | Ask for `review --help` or `review run --help` | Top-level help shows how to list reviewers and run a first review. Run help explains the target, default scope and format, and how to discover runner settings. Both work offline. |
| CLI-12 | Run against a valid scope with an unknown reviewer ID | Name the unknown ID and direct the caller to `review reviewers` on stderr. Do not start a runner or emit a result. |

### Installed distribution

| ID | Given / when | Then |
| --- | --- | --- |
| PKG-01 | Install or invoke the distribution with `uvx` against a separate local checkout | Launch the settled executable and review the caller-selected target. Resolve bundled reviewer resources from the installed package. |
| PKG-02 | Remove `hacks/` from a copy of the project | The package still builds, the CLI and production tests work, and documented production commands do not require `hacks/`. Production tests use pytest and do not import experiments. |
| PKG-03 | Use core operations or render without Codex or web modules | These operations remain usable without importing those modules. |

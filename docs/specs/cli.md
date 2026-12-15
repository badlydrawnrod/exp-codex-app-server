# Review CLI

**Status: Proposed.** The CLI should make review output usable by people and
other programs. This records the requested JSON, Markdown and HTML outputs;
it does not authorize implementation. The executable name and artifact schema
remain open.

## Run once, use later

The CLI has two responsibilities:

| Command | Responsibility |
| --- | --- |
| `review run TARGET --lenses LENS... [--reviewer REVIEWER] [--strategy STRATEGY] [--format FORMAT]` | Run the requested review and write its selected output to stdout. `STRATEGY` is `independent`, `sequential` or `joint`; `FORMAT` is `json` (default), `markdown` or `html`. Progress and diagnostics go to stderr. |
| `review render INPUT --format FORMAT` | Validate a saved artifact and write a Markdown or HTML report to stdout without invoking a reviewer. `INPUT` may be a file or `-` for stdin. |

Examples, using `review` as a placeholder executable name:

```sh
review run ./repository --lenses grug skeptic > review.json
review run ./repository --lenses grug skeptic --format markdown > review.md
review run ./repository --lenses grug skeptic --format html > review.html
review render review.json --format markdown > review.md
review render review.json --format html > review.html
```

`run` defaults to JSON. With `--format markdown` or `--format html`, it renders
the just-completed review directly through the same report path used by
`render`. It writes only the selected format; choosing a report does not also
write JSON. JSON remains available when requested and can be retained or
passed to another tool, then rendered later without Codex. During `run`, the
CLI captures source excerpts and known source identity into the artifact.
`render` uses those saved excerpts and does not read source paths from the
artifact or access the filesystem for source context.

`run` accepts a target, scope, one or more review lenses, and optional
guidance. Its strategy determines how the lenses are assigned to runs and
reviewer conversations:

| Strategy | Runs and reviewer conversations | Outcomes |
| --- | --- | --- |
| `independent` | One run and a separate reviewer conversation per lens, using the same reviewer implementation. Runs may execute concurrently. | Attempt every run even if another fails. Each run has its own result or failure. Preserve request order in the session even if runs finish in a different order. |
| `sequential` | One run per lens, in request order, using the same reviewer implementation and conversation. Later runs retain the conversation context from earlier runs. | Stop after the first failed run; do not start later lens runs. Preserve earlier results and the failure. Keep the full ordered request so unattempted lenses remain visible. |
| `joint` | One run and one reviewer conversation receive all selected lenses together in one request, using the same reviewer implementation. | Record one run outcome. Attribute findings to lenses when the reviewer reports attribution; do not imply independent per-lens outcomes. |

Each reviewer implementation owns the catalog of lenses it supports. The
values in `--lenses` must come from the selected reviewer's catalog.
`--reviewer` selects one reviewer implementation for the whole invocation; if
omitted, the configured default is used. The selected reviewer must support
every requested lens, or the invocation fails before any run starts. The
strategy changes how that reviewer applies the requested lenses; it does not
select a different reviewer implementation for each lens.

The session records the strategy, ordered lens request, reviewer assignment
and which runs share a conversation. Findings from different runs remain
separate and attributed; the command does not silently merge or deduplicate
them. Even for one run, the session is complete; extracting a bare result is
an explicit consumer choice that loses the request and other run outcomes.
A valid result with zero findings is successful. The proposed default
strategy is `joint`, matching the existing together-mode experiment.

## Output formats

`run` constructs the full review session before producing its selected
output. JSON is the versioned interchange artifact. Markdown and HTML are
deterministic presentations of that same session, not separate review runs.
`render` accepts the saved JSON artifact and uses the same Markdown and HTML
renderers. Selectors such as exact severity apply the same way to direct and
offline rendering.

### JSON

When JSON is selected, the artifact is self-describing and versioned, and
preserves enough context to understand what was requested, which runs
completed or failed, and what each successful run returned. It includes the
review target and finding locations. Each location includes a bounded source
excerpt when its source can be read, plus the identity of the captured source
when known. Record whether that source is known to match what the reviewer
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
source context. A captured excerpt does not prove the reviewer saw those exact
bytes unless that is established. If the source or cited lines are unavailable,
show the location and its source status without code.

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

`run` and `render` may select an exact severity when producing Markdown or
HTML. Filtering affects findings only; keep run outcomes, failures, original
summaries and original finding counts visible. Distinguish a successful empty
result, a filter with no matches and an incomplete or failed review. Rendering
a valid partial or failed artifact succeeds as a rendering operation;
consumers inspect the saved review status to assess coverage.

Proposed exit behavior:

| Command outcome | Exit | Output |
| --- | ---: | --- |
| `run` completed | 0 | Selected format: JSON artifact, Markdown or HTML |
| `run` partial or reviewer-failed | 1 | Selected format includes outcomes and failures |
| Invalid invocation or failure before a review can be recorded | nonzero | Diagnostic on stderr; no result |
| `render` has unreadable input or an invalid artifact | nonzero | Diagnostic on stderr; no report |
| `render` successfully renders a valid artifact, including partial or failed review | 0 | The requested complete report |

Stopping `run` stops the process as it would any small CLI utility. No saved
cancelled-run outcome is required, and an interrupted invocation may not
produce a complete result.

Before implementation, settle the artifact version policy. Source capture
must remain scoped to the review target and run, as in the
[source identity guidance](../architecture.md#identifying-the-reviewed-source).

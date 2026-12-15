# Review CLI

**Status: Proposed.** The CLI should make review output usable by people and
other programs. This records the requested JSON, Markdown and HTML outputs;
it does not authorize implementation. The executable name and artifact schema
remain open.

## Run once, use later

The CLI has two responsibilities:

| Command | Responsibility |
| --- | --- |
| `review run TARGET [--format FORMAT]` | Run the requested review and write its selected output to stdout. `FORMAT` is `json` (default), `markdown` or `html`. Progress and diagnostics go to stderr. |
| `review render INPUT --format FORMAT` | Validate a saved artifact and write a Markdown or HTML report to stdout without invoking a reviewer. `INPUT` may be a file or `-` for stdin. |

Examples, using `review` as a placeholder executable name:

```sh
review run ./repository > review.json
review run ./repository --format markdown > review.md
review run ./repository --format html > review.html
review render review.json --format markdown > review.md
```

`run` defaults to JSON. With `--format markdown` or `--format html`, it renders
the just-completed review directly through the same report path used by
`render`. It writes only the selected format; choosing a report does not also
write JSON. JSON remains available when requested and can be retained or
passed to another tool, then rendered later without Codex. Rendering a human
report uses the current source tree for code context.

`run` accepts a target, scope, one or more review lenses, and optional
guidance. It records the request, reviewer identity, run boundaries and each
run outcome alongside successful results. A partial or failed review still
produces a session describing its outcomes. Findings from different runs
remain separate and attributed; the command does not silently merge or
deduplicate them. Even for one run, the session is complete; extracting a
bare result is an explicit consumer choice that loses the request and other
run outcomes. A valid result with zero findings is successful.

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
completed or failed, and what each successful run returned. It includes
finding locations and the review target. It need not contain source excerpts:
downstream tools can use the locations with their own source access.

Keep findings, attribution, summaries, request, coverage and run outcomes in
the artifact. Do not put progress messages or presentation markup in JSON.
Run failures belong in the artifact. Invalid CLI input or a failure before a
review can be recorded produces a diagnostic on stderr and no result.

The exact field names and compatibility policy, plus cancellation
representation, remain open. Experimental artifact identifiers and finding
references are not yet stable contracts.

## Markdown and HTML excerpts

Human reports show code around cited locations. Resolve locations against the
current source tree for the review target, including a few surrounding lines
(three before and after by default). Use the same lookup for direct rendering
from `run` and for `render` of saved JSON. Read only files within the review
target; finding paths outside that target produce no excerpt.

The excerpt is current source context at report time. It may differ from the
bytes the reviewer saw, just as terminal output can become stale after a file
edit. Do not present it as a saved or verified copy of the reviewed source.
If the file or cited lines are unavailable, show the location without code.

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

Before implementation, settle the artifact version policy. Source lookup
must remain scoped to the review target and run, as in the
[source identity guidance](../architecture.md#identifying-the-reviewed-source).

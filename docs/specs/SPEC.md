# Behaviour index

## Review discovery

The [review discovery contract](review-discovery.md) defines accepted offline
listings of registered reviewers and runners, including runner capabilities.
Runner configuration and profile discovery remain deferred.

## Review CLI

The accepted [review CLI contract](cli.md) defines `review run` and
`review render`, including scope selection, preflight, execution strategies,
exit codes and the versioned session artifact. The installed CLI targets a
caller-selected local checkout. See the [repository commands](../../README.md#review-a-repository)
for usage and the [shared review path](../architecture.md#shared-review-path)
for component boundaries.

`run` writes a complete JSON session by default or renders Markdown or HTML
directly. `render` reads saved session JSON from a file or stdin without a
runner or source checkout. Both report formats retain coverage and outcomes
when filtering findings by severity. A reviewer with no applicable input is
distinct from a successful review with zero findings.

During `run`, the CLI captures bounded source context when available. The
artifact records known source identity and whether the captured text is known
to match what the runner examined. A working tree can change during review.

## Experiments

The following sections describe separate experimental interfaces in `hacks/`.
Their formats and commands are independent of the production CLI contract.

### Review output

**Current experiments.** The [accepted direction](../architecture.md#composable-review-tools)
calls for reusable review data. The scripts below do not yet share a versioned
interchange format.

Both JSON commands send progress to stderr. The shared
[ReviewResult](../../src/exp_codex_app_server/review_contract.py) contains a summary, per-reviewer
summaries and findings. The experimental outputs use a path, comparison side
(`base` or `head`) and nullable line numbers. Those coordinates alone do not
identify a revision or establish whether a working file has changed.

| Command | What a consumer receives on stdout |
| --- | --- |
| [review_json.py](../../hacks/review_json.py) | One validated `ReviewResult` on success. A review exception produces no result and exits nonzero. |
| [review_threads_json.py](../../hacks/review_threads_json.py) | A session with `mode`, `status` and `runs`, even in together mode. Each run retains its reviewers and either a result or an error. Partial and failed sessions exit nonzero. |

The [Codex adapter](../../hacks/codex_reviewer.py) requires a completed turn
and validates its final answer. It accepts an unphased message if there is
no explicit final answer. Commentary and partial answers cannot supply a
result. See the [controlled CLI tests](../../hacks/test_review_json.py).

A successful review may have zero findings. In separate mode, a consumer
can still use successful runs when another fails. Check both the exit code
and the session status before treating coverage as complete.

### Substituting a reviewer

**Experiment.** The single-result command defaults to `--engine codex`.
With `--engine pyproject`, the only lens is `toml-syntax`. It checks the
working copy of `pyproject.toml` at the root of the target directory.
Valid TOML yields zero findings. A TOML syntax error yields one finding
with the parser diagnostic. Both outcomes are successful reviews.

The input must be a readable, regular UTF-8 file. Missing files and
symlinks fail the run. The check accepts only repository scope and no
free-text guidance. Unsupported requests fail with a diagnostic on stderr,
a nonzero exit and no result. A caller
must be able to distinguish an incomplete check from valid TOML.

### Observing and cancelling a review

The shared [`run_review`](../../src/exp_codex_app_server/review_operation.py)
operation accepts an async `on_activity` callback and returns the runner's
result. Activity messages are for display. The reviewer awaits the callback,
so a slow callback delays the review and a callback exception can propagate.
Await the operation to learn the outcome.

Cancel the asyncio task and await it for cleanup. Cancellation before it
starts skips the review. During work, cancellation takes effect at an
await point and yields no result. The Codex adapter attempts to interrupt
an active turn before closing the client. A failed interrupt cannot turn
cancellation into success. The TOML check runs synchronously once parsing
starts. See the [operation tests](../../hacks/test_review_operation.py).

### Saved reports

**Experimental report command.** The [report command](../../README.md#render-a-saved-review-offline)
reads one `ReviewResult` from a file or stdin by default. Use `--session`
for the session from `review_threads_json.py`. It writes Markdown or standalone
HTML to stdout in input order. Malformed data, the wrong input shape or
inconsistent run and session outcomes produce an error on stderr, a nonzero
exit and no report. The command never opens source paths from the review.
It marks bare locations unverified.

Session reports show the execution mode, overall status and requested
lenses for each run. Each run retains its own result or failure. Rendering
a valid partial or failed session succeeds. That exit code describes report
generation. Check the session status for review coverage.

With either input, `--severity` selects an exact severity. Only findings
are filtered. The report labels the original summaries and shows how many
findings matched out of the original count. A successful run with no
findings, a filter with no matches and a failed run are distinct. Filtering
leaves the saved data, attribution and run boundaries intact.

The [Python experiment](../../hacks/test_report_sources.py) supplies trusted
source files separately. Each capture records a whole-file digest and,
optionally, the reviewed lines. Captures belong to one review and stay in
memory. The JSON producers do not collect them.

For the proposed standalone HTML color preference behaviour, see the focused
[HTML dark mode spec](html-dark-mode.md).

| Source at render time | What both reports show |
| --- | --- |
| Matches the captured digest | Reviewed lines if the range and encoding allow it. |
| Changed working file | Stale. Only a saved excerpt can supply code. |
| Missing file or replaced snapshot | Unavailable. Only a saved excerpt can supply code. |
| No unique capture for the location | Unverified. No code. |

### Interactive review

See the [current user workflow](../../README.md#run-an-interactive-review-server)
and [lifecycle tests](../../hacks/test_interactive_review_fastapi.py) for
completion, cancellation, failure, disconnect and concurrent start behaviour.

Cancelling a pending review clears the findings and restores the start
control, even before the first progress message. A disconnect also cancels
pending work. A new review can start after cleanup. Once the task has
finished, a cancel request cannot change its outcome. The endpoint returns
409 if the session is still open without a pending task and 404 if the
session ID no longer matches.

Add lasting contracts here or link a focused document from this index.
Follow the [specification rules](../engineering.md#specifications) when
recording decisions.

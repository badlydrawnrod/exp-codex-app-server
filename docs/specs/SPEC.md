# Behaviour index

## Review output

**Current experiments.** The [accepted direction](../architecture.md#composable-review-tools)
calls for reusable review data. The scripts below do not yet share a versioned
interchange format.

Both JSON commands send progress to stderr. The shared
[ReviewResult](../../src/exp_codex_app_server/review_contract.py) contains a summary, per-reviewer
summaries and findings. A location records a path, comparison side
(`base` or `head`) and nullable line numbers. Neither side identifies a
revision or tells a reader whether a working file has changed since review.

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

## Saved reports

**Current experiment.** The [report command](../../README.md#render-a-saved-review-offline)
reads one `ReviewResult` from a file or stdin. It writes Markdown or standalone
HTML to stdout in finding order. Malformed input or a session produces an
error on stderr, a nonzero exit and no report. The command never opens
source paths from the review. It marks bare locations unverified.

The [Python experiment](../../hacks/test_report_sources.py) supplies trusted
source files separately. Each capture records a whole-file digest and,
optionally, the reviewed lines. Captures belong to one review and stay in
memory. The JSON producers do not collect them.

| Source at render time | What both reports show |
| --- | --- |
| Matches the captured digest | Reviewed lines if the range and encoding allow it. |
| Changed working file | Stale. Only a saved excerpt can supply code. |
| Missing file or replaced snapshot | Unavailable. Only a saved excerpt can supply code. |
| No unique capture for the location | Unverified. No code. |

## Interactive review

See the [current user workflow](../../README.md#run-an-interactive-review-server)
and [lifecycle tests](../../hacks/test_interactive_review_fastapi.py) for
completion, cancellation, failure, disconnect and concurrent start behaviour.

Add lasting contracts here or link a focused document from this index.
Follow the [specification rules](../engineering.md#specifications) when
recording decisions.

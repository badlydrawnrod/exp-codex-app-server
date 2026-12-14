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

A successful review may have zero findings. In separate mode, a consumer
can still use successful runs when another fails. Check both the exit code
and the session status before treating coverage as complete.

## Interactive review

See the [current user workflow](../../README.md#run-an-interactive-review-server)
and [lifecycle tests](../../hacks/test_interactive_review_fastapi.py) for
completion, cancellation, failure, disconnect and concurrent start behaviour.

Add lasting contracts here or link a focused document from this index.
Follow the [specification rules](../engineering.md#specifications) when
recording decisions.

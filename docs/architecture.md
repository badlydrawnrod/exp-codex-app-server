# Architecture

## Composable review tools

**Accepted direction, 11 December 2026.** The developer chose independently
useful operations that exchange structured data. Run a review once and decide
later how to use it. See the [rationale](philosophy.md).

- **Produce.** Reviewers return validated data. The runner owns grouping,
  progress, cancellation and failures. Keep completion status available
  independently of live events.
- **Transform.** Filters and mergers should preserve attribution and produce
  reviews other consumers understand.
- **Present.** Aim to render saved reviews as Markdown, standalone HTML or
  interactive views without invoking Codex. Keep the preferred web stack,
  FastAPI and Datastar, in the presentation layer.
- **Act.** Keep observations distinct from assessments, plans and authorised
  edits. Findings alone never authorise changes.

Use typed Python values internally and versioned JSON between processes.
Reserve machine-readable stdout for results. Schema, compatibility policy,
commands and package layout remain open.

## Shared review path

These are the current experiments. Earlier standalone examples can have
their own models, prompts and execution paths.

| To change | Start in `hacks/` |
| --- | --- |
| Data and generated schema | [review_contract.py](../hacks/review_contract.py) defines SDK-independent Pydantic models. |
| Reviewer names, defaults and execution | [review_operation.py](../hacks/review_operation.py) runs a read-only turn and validates its final response. [skill_discovery.py](../hacks/skill_discovery.py) checks enabled names and exact paths. See [skill locations](skills.md#runtime-reviewers). |
| CLI output | [Compare both runners](specs/SPEC.md#review-output) before choosing a parser. |
| Static and interactive HTML | [use_skills_html_highlighted.py](../hacks/use_skills_html_highlighted.py) renders reports and also has a separate runner. Excerpts read the current checkout, which may differ from the reviewed revision. |
| Web sessions and cancellation | [interactive_review_fastapi.py](../hacks/interactive_review_fastapi.py) owns the task, queue, cleanup and Datastar patches. See [lifecycle tests](../hacks/test_interactive_review_fastapi.py). |

Check both static output and live navigation after markup changes. The server
extracts fragments using HTML markers. A client can disconnect before the
first activity event, so cleanup must cover initial patches too. The
[completed experiment](../FASTAPI_DATASTAR_EXPERIMENT_PLAN.md) records the
original scope and evidence.

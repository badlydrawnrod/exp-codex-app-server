# Review experiments

The scripts in `hacks/` explore different ways to use Codex. Start with the
specific workflow being changed. Earlier standalone examples can have their
own prompts, model definitions and execution paths.

## Shared review path

| Responsibility | Start here |
| --- | --- |
| Validated data and generated schema | [review_contract.py](../hacks/review_contract.py) defines the Pydantic models without SDK or UI dependencies. |
| Bundled reviewer selection | [review_operation.py](../hacks/review_operation.py) defines names and defaults. [skill_discovery.py](../hacks/skill_discovery.py) checks the enabled skill's name and resolved path against the bundled copy. |
| Read-only execution | [run_review](../hacks/review_operation.py) builds the prompt, starts the SDK turn, forwards activity, traces and the turn handle, and validates the final response. |
| CLI execution | [review_json.py](../hacks/review_json.py) runs one group. [review_threads_json.py](../hacks/review_threads_json.py) groups reviewers, schedules runs and reports failures. See the [output comparison](specs/SPEC.md). |
| HTML | [use_skills_html_highlighted.py](../hacks/use_skills_html_highlighted.py) owns the shared renderer, local source excerpts and a separate standalone review runner. |
| Interactive lifecycle | [interactive_review_fastapi.py](../hacks/interactive_review_fastapi.py) owns the active session, queue, cancellation, cleanup and Datastar patches. |

## When changing a boundary

Keep model output separate from execution events. A report consumer should
be able to use a validated value without starting a turn. Keep CLI logging,
HTTP and Datastar details with their respective callers. The web server
currently extracts fragments from the rendered page using HTML markers.
Check both static output and live navigation when changing that markup.

The highlighted renderer reads the current checkout. A location's side and
line numbers alone cannot establish that the excerpt matches the reviewed
revision. Account for that when experimenting with saved reports.

Contributor workflows and runtime reviewer skills have different consumers.
See the [skills catalogue](skills.md) before changing discovery or defaults.

The [completed FastAPI experiment](../FASTAPI_DATASTAR_EXPERIMENT_PLAN.md)
records the original scope and evidence. Its implementation choices apply
to that experiment. Moving reusable code into `src/`, unifying JSON formats
and adding consumers are separate design decisions.

# Behaviour index

## Review discovery

The [review discovery contract](review-discovery.md) defines accepted offline
listings of registered reviewers and runners, including runner capabilities.
Runner option discovery includes each runner's accepted option metadata so
people and programs can find its CLI controls. Runner configuration and profile
discovery remain deferred.

## Review CLI

The accepted [review CLI contract](cli.md) defines `review run` and
`review render`, including scope selection, preflight, execution strategies,
exit codes and the versioned session artifact. The installed CLI targets a
caller-selected local checkout. See the [repository commands](../../README.md#review-a-repository)
for usage and the [shared review path](../architecture.md#shared-review-path)
for component boundaries.

The [accepted interactive progress display](cli.md#interactive-progress-display)
describes an adaptive stderr view for terminal sessions and plain milestone
messages when stderr is redirected.

`run` writes a complete JSON session by default or renders Markdown or HTML
directly. `render` reads saved session JSON from a file or stdin without a
runner or source checkout. Both report formats retain coverage and outcomes
when filtering findings by severity. A reviewer with no applicable input is
distinct from a successful review with zero findings.

During `run`, the CLI captures bounded source context when available. The
artifact records known source identity and whether the captured text is known
to match what the runner examined. A working tree can change during review.

## Experiments

The [README](../../README.md#experiments-in-progress) lists experiments that
remain in progress because production has no equivalent capability. Their
commands, formats and tests are experimental and do not define production
contracts. The installed CLI contract above remains authoritative for
production behavior.

For standalone report appearance behavior, see the
[HTML appearance spec](html-dark-mode.md). Follow the
[specification rules](../engineering.md#specifications) when recording new
lasting contracts.

import asyncio
import io

import pytest

from exp_codex_app_server.orchestrate import ProgressEvent
from exp_codex_app_server.progress_display import ProgressDisplay, _phase


class TerminalBuffer(io.StringIO):
    def isatty(self):
        return True


def test_single_run_updates_one_terminal_line_and_finishes_with_newline(monkeypatch):
    monkeypatch.setenv("TERM", "xterm")
    stream = TerminalBuffer()
    now = [0.0]
    display = ProgressDisplay(stream, total_runs=1, clock=lambda: now[0])

    display.on_progress(ProgressEvent(("grug",), "codex", "started"))
    now[0] = 3.0
    display.on_progress(
        ProgressEvent(("grug",), "codex", "activity", "Inspecting repository files")
    )
    now[0] = 5.0
    display.on_progress(ProgressEvent(("grug",), "codex", "completed"))

    assert "\x1b[2K" in stream.getvalue()
    assert "grug · inspecting repository · 3s" in stream.getvalue()
    assert "\n" not in stream.getvalue()

    display.finish("completed")
    assert stream.getvalue().endswith("\r\n")
    assert "review completed · 1/1 finished · 5s" in stream.getvalue()


def test_concurrent_runs_render_and_redraw_a_dashboard(monkeypatch):
    monkeypatch.setenv("TERM", "xterm")
    stream = TerminalBuffer()
    now = [0.0]
    display = ProgressDisplay(stream, total_runs=2, clock=lambda: now[0])

    display.on_progress(ProgressEvent(("grug",), "codex", "started"))
    now[0] = 1.0
    display.on_progress(ProgressEvent(("skeptic",), "codex", "started"))
    assert "⠋" in stream.getvalue()
    assert stream.getvalue().endswith("skeptic · starting · 0s")
    now[0] = 2.0
    display.on_progress(ProgressEvent(("grug",), "codex", "completed"))
    now[0] = 4.0
    display.on_progress(ProgressEvent(("skeptic",), "codex", "completed"))
    display.finish("completed")

    output = stream.getvalue()
    assert "\x1b[2A\r" in output
    assert "Review · 1/2 finished" in output
    assert "Review · 2/2 finished" in output
    assert "grug" in output and "skeptic" in output
    assert output.endswith("\n")


def test_interactive_display_uses_subtle_status_colours(monkeypatch):
    monkeypatch.setenv("TERM", "xterm")
    monkeypatch.delenv("NO_COLOR", raising=False)
    stream = TerminalBuffer()
    display = ProgressDisplay(stream, total_runs=1, clock=lambda: 0.0)

    display.on_progress(ProgressEvent(("grug",), "codex", "started"))
    display.on_progress(ProgressEvent(("grug",), "codex", "completed"))

    output = stream.getvalue()
    assert "\x1b[36m" in output
    assert "\x1b[32m✓\x1b[0m" in output
    assert "\x1b[31m" not in output


def test_no_color_disables_sgr_but_keeps_terminal_redraw(monkeypatch):
    monkeypatch.setenv("TERM", "xterm")
    monkeypatch.setenv("NO_COLOR", "")
    stream = TerminalBuffer()
    display = ProgressDisplay(stream, total_runs=1, clock=lambda: 0.0)

    display.on_progress(ProgressEvent(("grug",), "codex", "started"))
    display.on_progress(ProgressEvent(("grug",), "codex", "failed"))

    output = stream.getvalue()
    assert "\x1b[2K" in output
    assert "\x1b[31m" not in output
    assert "! grug failed" in output


def test_interactive_heartbeat_matches_pi_spinner_cadence(monkeypatch):
    monkeypatch.setenv("TERM", "xterm")
    stream = TerminalBuffer()
    now = [0.0]
    display = ProgressDisplay(stream, total_runs=1, clock=lambda: now[0])
    display.on_progress(ProgressEvent(("grug",), "codex", "started"))
    intervals = []

    async def sleep_and_advance(interval):
        intervals.append(interval)
        now[0] += interval
        if len(intervals) == 5:
            raise asyncio.CancelledError

    monkeypatch.setattr(asyncio, "sleep", sleep_and_advance)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(display.heartbeat())

    assert intervals == [0.08] * 5
    output = stream.getvalue()
    assert output.count("\r\x1b[2K") == 5
    assert all(frame in output for frame in ("⠋", "⠙", "⠹", "⠸", "⠼"))


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Inspecting repository files", "inspecting repository"),
        ("Searching for review context", "searching context"),
        ("Using a connected tool", "using a tool"),
        ("Structured response received; validating it", "validating result"),
        ("I may use a tool to inspect the repository", "reviewing"),
        ("Repository inspection step finished", "reviewing"),
    ],
)
def test_phase_labels_only_match_known_runner_messages(message, expected):
    assert _phase(message) == expected


def test_redirected_stderr_gets_plain_milestones_without_heartbeat(monkeypatch):
    monkeypatch.setenv("TERM", "xterm")
    stream = io.StringIO()
    display = ProgressDisplay(stream, total_runs=1, clock=lambda: 2.0)

    display.on_progress(ProgressEvent(("grug",), "codex", "started"))
    display.on_progress(
        ProgressEvent(("grug",), "codex", "activity", "Inspecting repository files")
    )
    asyncio.run(display.heartbeat())
    display.on_progress(ProgressEvent(("grug",), "codex", "completed"))
    display.finish("completed")

    output = stream.getvalue()
    assert output == (
        "review: starting review (1 run planned)\nreview: grug completed (0s)\n"
    )
    assert "\x1b" not in output
    assert "\r" not in output

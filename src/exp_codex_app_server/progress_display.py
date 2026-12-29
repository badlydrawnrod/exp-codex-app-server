"""Render run progress on stderr without flooding an interactive terminal."""

from __future__ import annotations

import asyncio
import os
import shutil
import sys
import time
from dataclasses import dataclass
from typing import TextIO

from .orchestrate import ProgressEvent

_SPINNER = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")
_REFRESH_INTERVAL_SECONDS = 0.08


@dataclass
class _RunState:
    reviewers: tuple[str, ...]
    started_at: float
    state: str = "started"
    phase: str = "starting"
    finished_at: float | None = None


class ProgressDisplay:
    """Adapt progress output to stderr's destination."""

    def __init__(
        self,
        stream: TextIO = sys.stderr,
        *,
        total_runs: int,
        clock=time.monotonic,
    ) -> None:
        self.stream = stream
        self.total_runs = total_runs
        self.clock = clock
        try:
            is_terminal = stream.isatty()
        except AttributeError, OSError:
            is_terminal = False
        self.interactive = is_terminal and os.environ.get("TERM") != "dumb"
        self.colour = self.interactive and "NO_COLOR" not in os.environ
        self.runs: dict[tuple[str, ...], _RunState] = {}
        self.started_at: float | None = None
        self.dashboard = False
        self._single_line_open = False
        self._dashboard_drawn = False
        self._dashboard_rows = 0
        self._final_status: str | None = None

    def on_progress(self, event: ProgressEvent) -> None:
        now = self.clock()
        key = event.reviewers
        if event.state == "started":
            self.runs[key] = _RunState(event.reviewers, now)
            if self.started_at is None:
                self.started_at = now
            if not self.interactive:
                if len(self.runs) == 1:
                    noun = "run" if self.total_runs == 1 else "runs"
                    self._plain(
                        f"review: starting review ({self.total_runs} {noun} planned)"
                    )
                return
            if sum(run.finished_at is None for run in self.runs.values()) > 1:
                self.dashboard = True
            self._render(now)
            return

        run = self.runs.get(key)
        if run is None:
            return
        if event.state == "activity":
            run.state = "activity"
            run.phase = _phase(event.message or "")
        else:
            run.state = event.state
            run.finished_at = now
            run.phase = event.state

        if not self.interactive:
            if event.state in {"completed", "failed", "interrupted"}:
                duration = _duration(now - run.started_at)
                outcome = "failed" if event.state == "interrupted" else event.state
                self._plain(
                    f"review: {self._label(run.reviewers)} {outcome} ({duration})"
                )
            return
        self._render(now)

    async def heartbeat(self) -> None:
        """Refresh active terminal displays at Pi's 80 ms spinner cadence."""
        if not self.interactive:
            return
        while True:
            await asyncio.sleep(_REFRESH_INTERVAL_SECONDS)
            if any(run.finished_at is None for run in self.runs.values()):
                self._render(self.clock())

    def finish(self, status: str) -> None:
        """Leave the last interactive view readable and newline-terminated."""
        if not self.interactive or not self.runs:
            return
        self._final_status = status
        now = self.clock()
        if status in {"failed", "interrupted"}:
            for run in self.runs.values():
                if run.finished_at is None:
                    run.state = status
                    run.finished_at = now
        self._render(now, final=True)

    def _render(self, now: float, *, final: bool = False) -> None:
        if self.dashboard:
            self._render_dashboard(now, final=final)
        else:
            self._render_single(now, final=final)

    def _render_single(self, now: float, *, final: bool) -> None:
        run = next(reversed(self.runs.values()))
        elapsed = (
            _duration(now - self.started_at) if self.started_at is not None else "0s"
        )
        if final and self._final_status is not None:
            finished = sum(item.finished_at is not None for item in self.runs.values())
            icon = "✓" if self._final_status == "completed" else "!"
            message = (
                f"{icon} review {self._final_status} · "
                f"{finished}/{self.total_runs} finished · {elapsed}"
            )
        else:
            message = self._single_run_line(run, now)
        message = _fit(message, _terminal_width(self.stream))
        state = self._final_status if final else run.state
        message = self._style_marker(message, state or "activity")
        ending = "\r\n" if final else ""
        self.stream.write(f"\r\x1b[2K{message}{ending}")
        self.stream.flush()
        self._single_line_open = not final

    def _single_run_line(self, run: _RunState, now: float) -> str:
        duration = _duration(now - run.started_at)
        if run.state == "completed":
            return f"✓ {self._label(run.reviewers)} complete · {duration}"
        if run.state == "failed":
            return f"! {self._label(run.reviewers)} failed · {duration}"
        if run.state == "interrupted":
            return f"! {self._label(run.reviewers)} interrupted · {duration}"
        frame = _SPINNER[
            int((now - run.started_at) / _REFRESH_INTERVAL_SECONDS) % len(_SPINNER)
        ]
        phase = run.phase
        return f"{frame} {self._label(run.reviewers)} · {phase} · {duration}"

    def _render_dashboard(self, now: float, *, final: bool) -> None:
        elapsed = (
            _duration(now - self.started_at) if self.started_at is not None else "0s"
        )
        finished = sum(run.finished_at is not None for run in self.runs.values())
        header = f"Review · {finished}/{self.total_runs} finished · {elapsed}"
        if final and self._final_status is not None:
            header += f" · {self._final_status}"
        lines = [_fit(header, _terminal_width(self.stream))]
        for run in self.runs.values():
            duration = _duration(
                (run.finished_at if run.finished_at is not None else now)
                - run.started_at
            )
            if run.state == "completed":
                marker, detail = "✓", f"complete · {duration}"
            elif run.state == "failed":
                marker, detail = "!", f"failed · {duration}"
            elif run.state == "interrupted":
                marker, detail = "!", f"interrupted · {duration}"
            else:
                marker = _SPINNER[
                    int((now - run.started_at) / _REFRESH_INTERVAL_SECONDS)
                    % len(_SPINNER)
                ]
                detail = f"{run.phase} · {duration}"
            line = _fit(
                f"{marker} {self._label(run.reviewers)} · {detail}",
                _terminal_width(self.stream),
            )
            lines.append(self._style_marker(line, run.state))

        if self._dashboard_drawn:
            self.stream.write(f"\x1b[{self._dashboard_rows - 1}A\r")
        elif self._single_line_open:
            self.stream.write("\r\x1b[2K")
        for index, line in enumerate(lines):
            at_end = index == len(lines) - 1
            ending = "\n" if final or not at_end else ""
            self.stream.write(f"\r\x1b[2K{line}{ending}")
        self.stream.flush()
        self._dashboard_drawn = True
        self._dashboard_rows = len(lines)
        self._single_line_open = False

    def _label(self, reviewers: tuple[str, ...]) -> str:
        return "+".join(reviewers)

    def _plain(self, message: str) -> None:
        self.stream.write(message + "\n")
        self.stream.flush()

    def _style_marker(self, line: str, state: str) -> str:
        if not line:
            return line
        if state == "completed":
            return self._paint(line[0], "32") + line[1:]
        if state in {"failed", "interrupted"}:
            return self._paint(line[0], "31") + line[1:]
        return self._paint(line[0], "36") + line[1:]

    def _paint(self, value: str, code: str) -> str:
        if not self.colour:
            return value
        return f"\x1b[{code}m{value}\x1b[0m"


def _phase(message: str) -> str:
    """Map only known runner activity messages to concise display phases."""
    return {
        "Discovering the selected bundled reviewers": "preparing review",
        "Starting a read-only Codex review": "preparing review",
        "Reviewers are inspecting the selected scope": "inspecting repository",
        "Inspecting repository files": "inspecting repository",
        "Searching for review context": "searching context",
        "Using a connected tool": "using a tool",
        "Structured response received; validating it": "validating result",
    }.get(message, "reviewing")


def _duration(seconds: float) -> str:
    whole_seconds = max(0, int(seconds))
    minutes, remainder = divmod(whole_seconds, 60)
    if minutes:
        return f"{minutes}:{remainder:02d}"
    return f"{remainder}s"


def _terminal_width(stream: TextIO) -> int:
    try:
        return max(1, os.get_terminal_size(stream.fileno()).columns - 1)
    except AttributeError, OSError, ValueError:
        return max(1, shutil.get_terminal_size(fallback=(80, 24)).columns - 1)


def _fit(value: str, width: int) -> str:
    if len(value) <= width:
        return value
    if width == 1:
        return value[:1]
    return value[: width - 1] + "…"

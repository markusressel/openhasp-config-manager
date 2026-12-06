"""
The splash screen of the GUI: the name and the version of the app next to a plate, from the start of `gui` until the
main window paints for the first time. On a cold start (after an install or an upgrade, with nothing of Qt in the cache
of the disk) loading the command line, Qt and the modules of the GUI takes seconds without anything on the screen.

So it is a process of its own, in Tk (`screen`): Tk and its libraries are a fraction of Qt's, and the process starts
before anything of Qt is imported, from the entry point of the command line (`openhasp_config_manager.launcher`). Here
is the side of the GUI: `Splash` starts and ends the process, `StartTimes` logs how long each part of the start took,
and `step()` names what the start does now, for the splash screen and the log. This package imports nothing of Qt,
nor Tk, nor the rest of the app.
"""

import contextlib
import importlib.util
import logging
import os
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from typing import Optional

_LOGGER = logging.getLogger(__name__)

CLOSE_TIMEOUT = 3.0
"""Seconds the splash screen may take to end after its input ended, before it is killed (it rolls up in 0.15 s)."""
SLOW = 1.0
"""Seconds after which a step of the start (`step()`) is slow: the log names it, with its time."""


class Splash:
    """The process of the splash screen: `hide()` ends it, `close()` waits for it too (again: nothing)."""

    def __init__(self, process: Optional[subprocess.Popen]) -> None:
        self.process = process

    @classmethod
    def show(cls, version: str) -> "Splash":
        """Starts the splash screen; one that can't start (no X display for Tk) is one that shows nothing."""
        if not os.environ.get("DISPLAY"):
            return cls(None)
        if not has_tk():
            _LOGGER.info(f"No splash screen: this Python ({sys.executable}) has no Tk (tkinter)")
            return cls(None)
        try:
            process = subprocess.Popen(
                [sys.executable, "-I", "-m", f"{__name__}.screen", version],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            return cls(None)
        return cls(process)

    def tell(self, text: str) -> None:
        """What the start does now, "" for nothing: the splash screen shows it once it lasts (see `screen`)."""
        if self.process is None or self.process.stdin is None or self.process.stdin.closed:
            return
        try:
            self.process.stdin.write(f"{text}\n".encode())
            self.process.stdin.flush()
        except OSError:
            # the splash screen ended (e.g. Tk failed after it started)
            pass

    def hide(self) -> None:
        """Ends the splash screen without waiting for it: its input ends, and it rolls up."""
        if self.process is not None and self.process.stdin is not None and not self.process.stdin.closed:
            try:
                self.process.stdin.close()
            except OSError:
                pass

    def close(self) -> None:
        """Ends the splash screen and waits for its process."""
        self.hide()
        process, self.process = self.process, None
        if process is None:
            return
        try:
            process.wait(CLOSE_TIMEOUT)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def has_tk() -> bool:
    """Whether this Python has Tk, which the splash screen needs: it was built with it (`_tkinter`)."""
    return importlib.util.find_spec("_tkinter") is not None


def process_age() -> float:
    """Seconds since this process started, by the start time the kernel keeps (`/proc/self/stat`); 0 without it."""
    try:
        with open("/proc/self/stat") as file:
            # after the name in parentheses, which may hold spaces: the start time is the 22nd field
            fields = file.read().rsplit(")", 1)[1].split()
    except OSError:
        return 0.0
    started = int(fields[19]) / os.sysconf("SC_CLK_TCK")
    return time.clock_gettime(time.CLOCK_BOOTTIME) - started


class StartTimes:
    """How long each part of the start of the GUI took, for one line of the log (`summary()`)."""

    def __init__(
        self,
        before: float = 0.0,
        clock: Callable[[], float] = time.monotonic,
        tell: Optional[Callable[[str], None]] = None,
    ) -> None:
        self._clock = clock
        self._last = self._clock()
        self.parts: list[tuple[str, float]] = []
        if before > 0:
            self.parts.append(("Python", before))
        self.tell = tell or (lambda _doing: None)
        """Shows what the start does now (`Splash.tell`)."""
        self._steps: list[str] = []
        """The steps that run, the outer ones first (`step()`)."""

    @contextlib.contextmanager
    def step(self, doing: str) -> Iterator[None]:
        """
        A step of the start, e.g. "Reading the config directory": the splash screen shows it while it lasts (if it
        lasts), and the log names it if it is slow (`SLOW`). Steps may hold steps.
        """
        self._steps.append(doing)
        self.tell(doing)
        start = self._clock()
        try:
            yield
        finally:
            seconds = self._clock() - start
            self._steps.pop()
            self.tell(self._steps[-1] if self._steps else "")
            if seconds >= SLOW:
                _LOGGER.info(f"The start was slow: {doing} took {seconds:.2f} s")

    def mark(self, part: str) -> None:
        """`part` ends now."""
        now = self._clock()
        self.parts.append((part, now - self._last))
        self._last = now

    def summary(self) -> str:
        """
        The parts of the start as a timeline, a line each: when it began, how long it took and a bar of that, e.g.

            The window showed after 1.50 s:
              0.00 s  0.50 s  Python            ██████████
              0.50 s  0.25 s  the command line            █████
        """
        total = sum(seconds for _, seconds in self.parts)
        width = max((len(part) for part, _ in self.parts), default=0)
        lines = [f"The window showed after {total:.2f} s:"]
        start = 0.0
        for part, seconds in self.parts:
            offset, length = _bar(start, total), _bar(start + seconds, total) - _bar(start, total)
            lines.append(f"  {start:5.2f} s  {seconds:5.2f} s  {part:<{width}}  {' ' * offset}{'█' * length}".rstrip())
            start += seconds
        return "\n".join(lines)


BAR_WIDTH = 30
"""The characters of the bar of the whole start in `StartTimes.summary`."""


def _bar(seconds: float, total: float) -> int:
    """The characters of a bar up to `seconds` of `total`."""
    return round(BAR_WIDTH * seconds / total) if total > 0 else 0


class Start:
    """A start of the GUI: its splash screen and its times."""

    def __init__(self, splash: Splash, times: StartTimes) -> None:
        self.splash = splash
        self.times = times

    def shown(self) -> None:
        """The window showed: logs the times, ends the splash screen; what runs from now on is no step of the start."""
        global _starting
        if _starting is self:
            _starting = None
        self.times.mark("the first frame")
        _LOGGER.info(self.times.summary())
        self.splash.hide()

    def close(self) -> None:
        """The GUI ends (or could not start): the splash screen ends too, if it still shows."""
        global _starting
        if _starting is self:
            _starting = None
        self.splash.close()


_starting: Optional[Start] = None
"""The start that runs, until the window showed (see `begin()`)."""


def begin(version: str) -> Start:
    """
    Starts the splash screen: as early as possible, before anything of Qt (or the rest of the app) is imported. `step()`
    reports to it from now on, until it is `shown()` or closed.
    """
    global _starting
    age = process_age()
    splash = Splash.show(version)
    times = StartTimes(age, tell=splash.tell)
    times.mark("the splash screen")
    _starting = Start(splash, times)
    return _starting


def log_start_times() -> None:
    """The times of the start and its slow steps go to the standard error (the GUI configures no logging else)."""
    if not _LOGGER.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
        _LOGGER.addHandler(handler)
    _LOGGER.setLevel(logging.INFO)


def starting() -> Optional[Start]:
    """The start that runs (`begin()`), None once the window showed."""
    return _starting


def mark(part: str) -> None:
    """`part` of the start that runs ends now (`StartTimes.mark`), nothing outside of one."""
    if _starting is not None:
        _starting.times.mark(part)


@contextlib.contextmanager
def step(doing: str) -> Iterator[None]:
    """A step of the start that runs (`StartTimes.step`), nothing outside of one."""
    if _starting is None:
        yield
        return
    with _starting.times.step(doing):
        yield

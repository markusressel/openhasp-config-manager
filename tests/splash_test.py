"""
The splash screen of the GUI from its side (Qt-free), and the times of its start.
"""

import logging
import subprocess

import pytest

from openhasp_config_manager.gui import splash
from openhasp_config_manager.gui.splash import Splash, Start, StartTimes, process_age, step
from openhasp_config_manager.gui.splash.screen import DOING_AFTER, Doing, place
from openhasp_config_manager.launcher import wants_gui


def test_the_times_of_the_start_add_up_to_when_the_window_showed():
    now = iter([10.0, 10.25, 11.0]).__next__
    times = StartTimes(0.5, clock=now)

    times.mark("the command line")
    times.mark("the window")

    assert times.parts == [("Python", 0.5), ("the command line", 0.25), ("the window", 0.75)]
    # a line per part: when it began, how long it took, and a bar of 30 characters for the whole start
    assert times.summary().split("\n") == [
        "The window showed after 1.50 s:",
        "   0.00 s   0.50 s  Python            ██████████",
        "   0.50 s   0.25 s  the command line            █████",
        "   0.75 s   0.75 s  the window                       ███████████████",
    ]


def test_this_process_started_a_moment_ago():
    assert 0 < process_age() < 24 * 3600


def test_a_step_of_the_start_shows_while_it_runs_and_the_log_names_it_when_it_is_slow(caplog, monkeypatch):
    caplog.set_level(logging.INFO)
    now = iter([0.0, 1.0, 1.1, 1.2, 4.2, 4.3]).__next__
    told = []
    start = Start(Splash(None), StartTimes(clock=now, tell=told.append))
    monkeypatch.setattr(splash, "_starting", start)

    with step("Building the window"), step("Reading the config directory"):
        pass
    start.shown()
    with step("Opening a tab"):
        # after the start: no step
        pass

    assert told == ["Building the window", "Reading the config directory", "Building the window", ""]
    assert "The start was slow: Building the window took 3.20 s" in caplog.text
    assert "Reading the config directory" not in caplog.text
    assert "The window showed after 4.30 s" in caplog.text
    assert splash.starting() is None


def test_the_splash_screen_shows_a_step_once_it_lasts():
    doing = Doing()

    doing.read(b"Loading Qt", 10.0)
    assert doing.shown(12.0) == ""
    doing.read(b" and the modules\nReading", 10.0)
    assert doing.shown(10.5) == ""
    assert doing.shown(10.0 + DOING_AFTER) == "Loading Qt and the modules"

    doing.read(b" the config directory\n\n", 12.0)
    assert doing.shown(14.0) == ""


def test_the_splash_screen_ends_with_the_gui(monkeypatch):
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.setattr(splash, "has_tk", lambda: True)
    popen = subprocess.Popen
    # `cat` ends with its input, as the splash screen does (which would show on the display)
    monkeypatch.setattr(subprocess, "Popen", lambda args, **kwargs: popen(["cat"], **kwargs))
    shown = Splash.show("1.2.3")
    process = shown.process
    assert process is not None
    shown.tell("Starting Qt")
    assert process.poll() is None

    shown.close()

    assert process.returncode == 0
    assert shown.process is None


def test_without_a_display_there_is_no_splash_screen(monkeypatch):
    monkeypatch.delenv("DISPLAY", raising=False)

    shown = Splash.show("1.2.3")

    assert shown.process is None
    shown.tell("Starting Qt")
    shown.close()


def test_the_splash_screen_goes_to_the_middle_of_the_monitor_under_the_pointer():
    left, right = ((0, 0, 1920, 1080), True), ((1920, 0, 3840, 2160), False)
    size = (600, 340)

    assert place(size, [left, right], (2500, 100), (0, 0, 5760, 2160)) == (3540, 910, 600, 340)
    # the pointer on no monitor: the primary one
    assert place(size, [left, right], (-5, -5), (0, 0, 5760, 2160)) == (660, 370, 600, 340)
    # no monitors known: the whole screen
    assert place(size, [], (0, 0), (0, 0, 1600, 900)) == (500, 280, 600, 340)


@pytest.mark.parametrize(
    "args, expected",
    [
        (["gui"], True),
        (["gui", "-c", "./openhasp-configs"], True),
        (["gui", "--help"], False),
        (["check", "-c", "gui"], False),
        ([], False),
    ],
)
def test_only_starting_the_gui_shows_the_splash_screen(args, expected):
    assert wants_gui(args) == expected


def test_without_tk_there_is_no_splash_screen_and_the_log_says_why(monkeypatch, caplog):
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.setattr(splash, "has_tk", lambda: False)

    with caplog.at_level(logging.INFO, logger=splash.__name__):
        shown = Splash.show("1.2.3")

    assert shown.process is None
    assert "has no Tk" in caplog.text

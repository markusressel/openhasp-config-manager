"""The window in Qt Quick starts (`OHCM_GUI=quick`), and its first frame ends the splash screen."""

import os
from pathlib import Path

import pytest

from openhasp_config_manager.cli.gui import wants_quick
from openhasp_config_manager.gui.domain.tokens import ThemeMode
from openhasp_config_manager.gui.quick.app import when_drawn
from openhasp_config_manager.gui.quick.engine import QML_CACHE, cache_qml_in_memory
from tests import TestBase

SHOTS = os.environ.get("OHCM_SHOTS")
"""A directory to save screenshots of the tests into, to look at them."""


@pytest.mark.parametrize("mode", [ThemeMode.DARK, ThemeMode.LIGHT])
def test_the_window_shows_its_center_placeholder(make_ui, mode):
    ui = make_ui(mode=mode)

    assert ui.shows("center_placeholder")
    assert ui.text("config_dir") == str(TestBase.cfg_root)
    image = ui.grab(Path(SHOTS) / f"window_{mode}.png" if SHOTS else None)
    assert not image.isNull()


def test_the_first_frame_is_reported_once(make_ui):
    ui = make_ui()
    frames: list[str] = []
    when_drawn(ui.window, lambda: frames.append("drawn"))

    ui.window.update()
    ui.wait_until(lambda: frames == ["drawn"])
    ui.window.update()
    ui.grab()

    assert frames == ["drawn"]


def test_only_quick_starts_the_quick_window():
    assert wants_quick({"OHCM_GUI": "quick"})
    assert not wants_quick({})
    assert not wants_quick({"OHCM_GUI": "widgets"})


def test_the_qml_cache_goes_to_the_runtime_directory_unless_chosen():
    environ = {"XDG_RUNTIME_DIR": "/run/user/1000"}
    cache_qml_in_memory(environ)
    assert environ[QML_CACHE] == "/run/user/1000/openhasp-config-manager/qmlcache"

    chosen = {"XDG_RUNTIME_DIR": "/run/user/1000", QML_CACHE: "/somewhere"}
    cache_qml_in_memory(chosen)
    assert chosen[QML_CACHE] == "/somewhere"

    without: dict[str, str] = {}
    cache_qml_in_memory(without)
    assert QML_CACHE not in without

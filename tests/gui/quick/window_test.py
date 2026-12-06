"""The window in Qt Quick starts (`OHCM_GUI=quick`), and its first frame ends the splash screen."""

import os
from pathlib import Path

import pytest

from openhasp_config_manager.cli.gui import wants_quick
from openhasp_config_manager.gui.domain.tokens import ThemeMode
from openhasp_config_manager.gui.quick.app import when_drawn
from openhasp_config_manager.gui.quick.engine import QML_CACHE, cache_qml_in_memory

SHOTS = os.environ.get("OHCM_SHOTS")
"""A directory to save screenshots of the tests into, to look at them."""


@pytest.mark.parametrize("mode", [ThemeMode.DARK, ThemeMode.LIGHT])
def test_the_window_asks_to_choose_a_device(make_ui, mode):
    ui = make_ui(mode=mode)

    assert ui.shows("centerMessage")
    assert ui.text("centerMessage_title") == "Select a device"
    assert ui.text("status_device") == "No device"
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


def test_qml_reaches_the_owners_of_shared_state(async_loop, broker, make_ui, tmp_path):
    from PyQt6.QtQml import QQmlExpression

    from tests.gui.helpers import create_editor_cfg_root
    from tests.helpers import create_config_manager

    ui = make_ui(config_manager=create_config_manager(create_editor_cfg_root(tmp_path)))
    ui.app.tabs.openDevice("test_device")
    assert ui.app.tabs.message["kind"] == "", ui.app.tabs.message

    def evaluate(source: str):
        value, undefined = QQmlExpression(ui.engine.rootContext(), ui.window, source).evaluate()
        assert not undefined, source
        return value

    assert evaluate("app.config.deviceNames") == ["test_device"]
    assert evaluate("app.tabs.editor.hasSession") is True
    assert evaluate("app.tabs.activeId") == "dev:test_device"
    assert evaluate("app.tabs.editor.plate.canLive") is True
    assert evaluate("app.plates.activeStatus.text") == "Connecting…"
    assert evaluate("app.dialogs.dialog.open") is False
    assert evaluate("app.tabs.message.kind") == ""


def test_the_windows_have_the_icon_of_the_app(qapp):
    from PyQt6.QtGui import QIcon

    from openhasp_config_manager.cli.gui import ICON, set_window_icon
    from tests import TestBase

    previous = qapp.windowIcon()
    try:
        set_window_icon(qapp)
        assert not qapp.windowIcon().pixmap(64, 64).isNull()
    finally:
        qapp.setWindowIcon(previous if not previous.isNull() else QIcon())
    # the copy in the package is the icon of the docs
    assert ICON.read_bytes() == (Path(TestBase.cfg_root).parent.parent / "docs" / "images" / "icon.svg").read_bytes()

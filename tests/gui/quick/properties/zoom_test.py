"""
The scale of the whole window (View > Zoom UI) and the one font size of the code views (Ctrl+wheel in Page JSONL), in
the window. Screenshots of the window at 150 % and 200 % with `OHCM_SHOTS`.
"""

import os
from pathlib import Path

import pytest
from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QGuiApplication, QWheelEvent

from openhasp_config_manager.gui.domain.tokens import ThemeMode
from openhasp_config_manager.gui.quick.engine import theme_of
from openhasp_config_manager.gui.quick.shared.code_font import FONT_SIZE_KEY
from openhasp_config_manager.gui.quick.theme import SCALE_KEY
from tests.helpers import create_config_manager

SHOTS = os.environ.get("OHCM_SHOTS")
"""A directory to save screenshots of the tests into, to look at them."""

CTRL_SHIFT = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier


@pytest.fixture
def open_ui(async_loop, broker, make_ui, cfg):
    """The window with the test device open on page 9."""

    def make(mode=ThemeMode.DARK):
        ui = make_ui(mode=mode, config_manager=create_config_manager(cfg))
        ui.app.tabs.openDevice("test_device")
        ui.app.tabs.editor.go_to_page(9)
        ui.settle()
        return ui

    return make


def wheel(ui, item, modifiers: Qt.KeyboardModifier) -> None:
    """A step of the wheel up over the middle of `item`."""
    at = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
    event = QWheelEvent(
        at,
        ui.window.mapToGlobal(at),
        QPoint(),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        modifiers,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QGuiApplication.sendEvent(ui.window, event)
    ui.settle()


def test_the_ui_zoom_keys_scale_the_tokens_and_the_items(open_ui, settings):
    ui = open_ui()
    theme = theme_of(ui.engine)
    rail_button = ui.item("railButton_files_dock")
    assert rail_button.width() == 28

    ui.key(Qt.Key.Key_Equal, CTRL_SHIFT)

    assert theme.scalePercent == 110
    assert theme.controlHeight == 35
    assert settings.value(SCALE_KEY, type=int) == 110
    assert rail_button.width() == theme.size["rail"] == 31

    ui.key(Qt.Key.Key_Minus, CTRL_SHIFT)
    ui.key(Qt.Key.Key_Minus, CTRL_SHIFT)
    assert theme.scalePercent == 90

    ui.key(Qt.Key.Key_0, CTRL_SHIFT)
    assert theme.scalePercent == 100
    assert rail_button.width() == 28


def test_ctrl_wheel_in_page_jsonl_zooms_the_font_of_all_code_views(open_ui, settings):
    ui = open_ui()
    ui.app.toolWindows.open("page_jsonl_dock")
    ui.settle()
    size = ui.app.codeFont.size

    wheel(ui, ui.item("pageJsonl_lines"), Qt.KeyboardModifier.ControlModifier)

    assert ui.app.codeFont.size == ui.app.code.fontSize == size + 1
    assert settings.value(FONT_SIZE_KEY, type=int) == size + 1
    text = ui.items("pageJsonl_line")[0].childItems()[0]
    assert text.property("font").pointSize() == size + 1


@pytest.mark.skipif(not SHOTS, reason="screenshots only with OHCM_SHOTS")
@pytest.mark.parametrize("mode", list(ThemeMode))
@pytest.mark.parametrize("percent", [100, 150, 200])
def test_screenshots_of_the_scaled_window(open_ui, mode, percent):
    ui = open_ui(mode)
    ui.app.toolWindows.open("page_jsonl_dock")
    ui.app.toolWindows.open("properties_dock")
    ui.window.resize(1600, 1000)
    theme_of(ui.engine).setScale(percent)
    ui.grab(Path(SHOTS) / f"scale_{percent}_{mode}.png")

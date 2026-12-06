"""
Flows of the tabs that `tests/gui/device_tabs_test.py` and `tests/gui/part_tabs_test.py` checked in the widget window and
no other test of the window in Qt Quick does: Ctrl+Z undoes in the draft of the active tab, and the bar of a part tab
stays one line in a small window, also with a larger font.
"""

from pathlib import Path

import pytest
from PyQt6.QtCore import QPointF, Qt

from tests.gui.quick.flows.conftest import shot
from tests.gui.quick.shared.helpers import find_object
from tests.gui.quick.shared.part_tabs_test import OTHER_DEVICE, two_devices
from tests.helpers import TEST_DEVICE

CTRL = Qt.KeyboardModifier.ControlModifier

# a plain object of the other device (`two_devices` gives it only an included part)
OWN_JSONL = '{"page": 1, "id": 8, "obj": "label", "x": 10, "y": 250, "text": "Own"}\n'


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    root = two_devices(tmp_path)
    (root / "devices" / OTHER_DEVICE / "own.jsonl").write_text(OWN_JSONL)
    (root / "devices" / OTHER_DEVICE / "boot.cmd").write_text("run L:/page.jsonl\nrun L:/own.jsonl\n")
    return root


@pytest.fixture
def font_scale(qapp, request):
    """The font of the application, `request.param` times as large, while the test runs (before the window is made)."""
    from PyQt6.QtGui import QGuiApplication

    default = QGuiApplication.font()
    font = QGuiApplication.font()
    font.setPointSizeF(default.pointSizeF() * request.param)
    QGuiApplication.setFont(font)
    yield request.param
    QGuiApplication.setFont(default)


def test_ctrl_z_undoes_in_the_draft_of_the_active_tab(make_window):
    # GIVEN: an edit in the tab of each device
    ui = make_window()
    first = ui.app.tabs.session
    first.set_source_value(find_object(first, 1), "x", 41)
    ui.app.tabs.openDevice(OTHER_DEVICE)
    ui.wait_until(lambda: ui.app.tabs.activeId == f"dev:{OTHER_DEVICE}" and ui.app.tabs.editor.session is not None)
    second = ui.app.tabs.session
    assert second is not first
    second.set_source_value(find_object(second, 8), "x", 42)
    ui.focus("plateCanvas")

    # WHEN
    ui.key(Qt.Key.Key_Z, CTRL)

    # THEN: the edit of the active tab is undone, the other one stays
    assert find_object(second, 8)["x"] == 10
    assert find_object(first, 1)["x"] == 41
    assert first.undo_description is not None


@pytest.mark.parametrize("font_scale", [1, 1.5], indirect=True)
def test_the_bar_of_a_part_tab_stays_one_line_in_a_small_window(font_scale, make_window, cfg_root):
    # GIVEN
    ui = make_window()
    ui.window.resize(900, 600)
    ui.app.commands.trigger("edit_mode")
    ui.settle()

    # WHEN
    ui.app.tabs.edit_part((cfg_root / "common" / "parts" / "tile.jsonl").resolve())
    ui.settle()

    # THEN: the center keeps clear of the Properties, and the bar is one row with all of its buttons
    assert ui.app.tabs.activeId == f"part:{TEST_DEVICE}:common/parts/tile.jsonl"
    assert ui.app.toolWindows.isOpen("properties_dock")
    bar, done = ui.item("partModeBar"), ui.item("partModeBar_done")
    side = ui.item("side_right")
    assert bar.mapToScene(QPointF(bar.width(), 0)).x() <= side.mapToScene(QPointF(0, 0)).x()
    assert bar.height() < 2 * done.height()
    assert done.mapToItem(bar, QPointF(done.width(), 0)).x() <= bar.width()
    assert ui.item("widgetPicker").property("compact") is True
    ui.grab(shot(f"part_bar_small_{font_scale}"))

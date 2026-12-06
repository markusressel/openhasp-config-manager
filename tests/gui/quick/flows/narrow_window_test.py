"""
A small window (900 x 600 with the Properties open), also with a 1.5 times larger font: the actions of the plate above
the preview and the buttons below the Files tree give way to their icons instead of being cut off or elided.
"""

import pytest
from PyQt6.QtCore import QPointF

from openhasp_config_manager.gui.domain.tool_window_rails import Slot
from tests.gui.quick.flows.conftest import shot
from tests.gui.quick.flows.tabs_parity_test import font_scale  # noqa: F401 (a fixture)
from tests.helpers import TEST_DEVICE


@pytest.fixture
def small_window(font_scale, make_window):  # noqa: F811
    ui = make_window()
    ui.window.resize(900, 600)
    ui.app.commands.trigger("edit_mode")
    ui.settle()
    assert ui.app.toolWindows.isOpen("properties_dock")
    return ui


def right_edge(item, of) -> float:
    return item.mapToItem(of, QPointF(item.width(), 0)).x()


@pytest.mark.parametrize("font_scale", [1, 1.5], indirect=True)
def test_the_actions_of_the_plate_fit_next_to_the_tabs(small_window, font_scale):  # noqa: F811
    ui = small_window

    # THEN: Live preview, Clear page and Restore plate are inside the bar, and the title of the tab of the device is still seen
    bar = ui.item("tabsBar")
    for name in ("livePreview", "clearPage", "restorePlate"):
        assert right_edge(ui.item(name), bar) <= bar.width(), name
    assert bar.property("compact") is True
    tabs = ui.item("tabsList")
    assert right_edge(ui.item(f"tabTitle_dev:{TEST_DEVICE}"), tabs) <= tabs.width()
    ui.grab(shot(f"tabs_bar_small_{font_scale}"))


@pytest.mark.parametrize("font_scale", [1, 1.5], indirect=True)
def test_the_buttons_below_the_files_are_never_elided(small_window, font_scale):  # noqa: F811
    ui = small_window

    # THEN: each button shows its whole label, or only its icon
    for name in ("save", "revert", "deploy"):
        button = ui.item(f"fileButton_{name}")
        assert button.property("implicitWidth") <= button.width(), name
    ui.grab(shot(f"file_buttons_small_{font_scale}"))


def test_a_wide_window_shows_the_labels(make_window):
    # a window and a Files view wide enough for any font the machine has (CI's fonts are wider than ours)
    ui = make_window()
    ui.window.resize(2400, 1400)
    # the Files view at the bottom, where it is as wide as the window
    ui.app.toolWindows.move("files_dock", Slot.BOTTOM_LEFT.value, 0)
    ui.app.toolWindows.open("files_dock")
    ui.settle()

    assert ui.item("tabsBar").property("compact") is False
    assert ui.item("fileButtons").property("compact") is False

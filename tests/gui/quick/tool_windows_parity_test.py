"""
The tool windows (`window/tool_windows.py`) without a window: what `tests/gui/tool_window_rails_test.py`
(`test_a_dock_added_later_gets_a_button`) checked and `tool_windows_test.py` doesn't. The widget window could add a dock
at any time; in the window in Qt Quick every view is a `ToolView`, so "later" is a view that a remembered arrangement
doesn't know yet (a new version of the app).
"""

from openhasp_config_manager.gui.domain.tool_window_rails import Slot
from openhasp_config_manager.gui.quick.window.tool_windows import VIEWS, ToolView, ToolWindows


def _buttons(tools: ToolWindows, slot: Slot) -> list[str]:
    return tools.places[slot.value].buttons.keys()


def test_a_view_the_remembered_arrangement_does_not_know_gets_its_place_and_a_button(qapp):
    # GIVEN: an arrangement remembered by an earlier version, with the logs moved and open
    earlier = ToolWindows()
    earlier.move("logs_dock", Slot.LEFT_TOP.value, -1)
    earlier.open("logs_dock")
    later = ToolView("later_dock", "Later", "clock-outline", Slot.BOTTOM_LEFT)
    right = ToolView("right_dock", "Right", "dock-right", Slot.RIGHT_BOTTOM, is_open=True)

    # WHEN: the app starts with two more views
    tools = ToolWindows(VIEWS + (later, right))

    # THEN: the remembered arrangement stays
    assert _buttons(tools, Slot.LEFT_TOP) == ["devices_dock", "logs_dock"]
    assert tools.isOpen("logs_dock")

    # THEN: the new views are in their places, after the views there, with their buttons
    assert _buttons(tools, Slot.BOTTOM_LEFT) == ["jsonl_dock", "page_jsonl_dock", "later_dock"]
    assert not tools.isOpen("later_dock")
    assert _buttons(tools, Slot.RIGHT_BOTTOM) == ["live_device_dock", "right_dock"]
    assert tools.isOpen("right_dock") and not tools.isOpen("live_device_dock")
    assert dict(tools.views.rows)["later_dock"]["title"] == "Later"

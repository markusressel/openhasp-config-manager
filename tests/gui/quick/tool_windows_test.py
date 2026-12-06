"""
The tool windows of the Qt Quick window (`window/tool_windows.py`, `ToolWindowArea.qml`): what the widget rails do
(`tests/gui/tool_window_rails_test.py`), driven with the mouse and the keys.
"""

import json
import os
from pathlib import Path

from PyQt6.QtCore import QPoint, QPointF, QSettings, Qt, QUrl

from openhasp_config_manager.gui.domain.tool_window_rails import LAYOUT_KEY, SHOW_RAILS_KEY, Slot

SHOTS = os.environ.get("OHCM_SHOTS")


def _shot(ui, name: str) -> None:
    if SHOTS:
        ui.grab(Path(SHOTS) / f"tool_windows_{name}.png")


def _buttons(ui, slot: str) -> list[str]:
    """The names of the views whose buttons the group of a place shows, in their order."""
    return ui.app.toolWindows.places[slot].buttons.keys()


def _host_of(ui, name: str) -> str:
    """The place a view is shown in ("" while it is parked)."""
    holder = ui.item(f"toolView_{name}").parentItem()
    return holder.objectName().removeprefix("hostBody_") if holder.objectName().startswith("hostBody_") else ""


def _scene_center(item) -> QPoint:
    return item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()


def test_the_views_start_in_their_places(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows

    assert _buttons(ui, "left_top") == ["devices_dock"]
    assert _buttons(ui, "left_bottom") == ["files_dock"]
    assert _buttons(ui, "right_top") == ["properties_dock"]
    assert _buttons(ui, "right_bottom") == ["live_device_dock"]
    assert _buttons(ui, "bottom_left") == ["jsonl_dock", "page_jsonl_dock"]
    assert _buttons(ui, "bottom_right") == ["logs_dock"]
    assert tools.layout.open == {"devices_dock", "files_dock", "jsonl_dock"}
    assert _host_of(ui, "devices_dock") == "left_top"
    assert _host_of(ui, "jsonl_dock") == "bottom_left"
    assert _host_of(ui, "logs_dock") == ""
    assert not ui.shows("side_right")
    # a closed view isn't built
    assert ui.find("partScope_logs") is None
    assert ui.item("railButton_devices_dock").property("checked") is True
    assert ui.shows("centerMessage")
    # the compact Devices view takes what it asks for, the Files view the rest
    assert ui.item("host_left_top").height() < ui.item("host_left_bottom").height()
    _shot(ui, "start")


def test_a_click_opens_a_view_and_closes_the_other_one_of_its_place(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows
    opened: list[tuple[str, bool]] = []
    tools.viewOpened.connect(lambda name, is_open: opened.append((name, is_open)))

    # WHEN: the Page JSONL of the place of the Code
    ui.click("railButton_page_jsonl_dock")

    # THEN
    assert tools.layout.open == {"devices_dock", "files_dock", "page_jsonl_dock"}
    assert opened == [("jsonl_dock", False), ("page_jsonl_dock", True)]
    assert _host_of(ui, "page_jsonl_dock") == "bottom_left"
    assert _host_of(ui, "jsonl_dock") == ""
    assert ui.item("railButton_page_jsonl_dock").property("checked") is True
    assert ui.item("railButton_jsonl_dock").property("checked") is False

    # WHEN: the Logs of the other place of the bottom, and the views at the right
    ui.click("railButton_logs_dock")
    ui.click("railButton_properties_dock")
    ui.click("railButton_live_device_dock")

    # THEN: open together, the side split
    ui.grab()
    assert _host_of(ui, "logs_dock") == "bottom_right"
    assert _host_of(ui, "page_jsonl_dock") == "bottom_left"
    top, bottom = ui.item("host_right_top"), ui.item("host_right_bottom")
    assert top.isVisible() and bottom.isVisible()
    assert abs(top.height() - bottom.height()) <= 1
    _shot(ui, "all_open")

    # WHEN: clicked again, and closed with the button of its header
    ui.click("railButton_page_jsonl_dock")
    ui.click("toolHide_logs_dock")

    # THEN: the bottom side closes
    assert not ui.shows("side_bottom")
    assert not tools.isOpen("logs_dock")


def test_keys_open_a_view_and_its_menu(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows

    # Tab reaches the buttons (after the views next to them), Space and Enter press them
    for _ in range(60):
        ui.key(Qt.Key.Key_Tab)
        if ui.window.activeFocusItem() is ui.item("railButton_logs_dock"):
            break
    assert ui.window.activeFocusItem() is ui.item("railButton_logs_dock")
    ui.key(Qt.Key.Key_Space)
    assert tools.isOpen("logs_dock")
    ui.key(Qt.Key.Key_Return)
    assert not tools.isOpen("logs_dock")

    # the Menu key and Shift+F10 open its menu
    ui.key(Qt.Key.Key_F10, Qt.KeyboardModifier.ShiftModifier)
    menu = ui.object("toolWindowMenu")
    assert menu.property("visible") is True
    ui.key(Qt.Key.Key_Escape)
    assert menu.property("visible") is False
    ui.key(Qt.Key.Key_Menu)
    assert menu.property("visible") is True
    ui.key(Qt.Key.Key_Escape)
    # the focus is back on the button
    assert ui.window.activeFocusItem() is ui.item("railButton_logs_dock")


def test_a_button_is_dragged_to_another_rail_and_back(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows
    view = ui.item("toolView_devices_dock")
    content = ui.item("partScope_devices")
    button = ui.item("railButton_devices_dock")
    right = ui.item("rail_right")

    # WHEN: dragged to the lower half of the right rail
    end = right.mapToScene(QPointF(right.width() / 2, right.height() - 5)).toPoint()

    def halfway():
        # the picture follows the mouse (once the button is drawn into it), the rail marks where it goes
        ui.wait_until(lambda: ui.grab() is not None and ui.shows("toolDragGhost"))
        assert ui.shows("toolDragGhost")
        assert ui.shows("dropMark_right")
        _shot(ui, "dragging")

    ui.drag(_scene_center(button), end, halfway=halfway)

    # THEN: at the end of the group of the right bottom, still open, the live device of its place still closed
    assert _buttons(ui, "right_bottom") == ["live_device_dock", "devices_dock"]
    assert _buttons(ui, "left_top") == []
    assert tools.layout.slot_of("devices_dock") == Slot.RIGHT_BOTTOM
    assert _host_of(ui, "devices_dock") == "right_bottom"
    # the same view, with what was built in it
    assert ui.item("toolView_devices_dock") is view
    assert ui.item("partScope_devices") is content
    assert not ui.shows("toolDragGhost")
    # the left rail stays, to take drops
    assert ui.shows("rail_left")
    _shot(ui, "moved")

    # WHEN: back to the top of the left rail
    ui.grab()
    left = ui.item("rail_left")
    ui.drag(_scene_center(ui.item("railButton_devices_dock")), left.mapToScene(QPointF(left.width() / 2, 5)).toPoint())

    # THEN
    assert _buttons(ui, "left_top") == ["devices_dock"]
    assert _host_of(ui, "devices_dock") == "left_top"


def test_a_view_moves_with_its_menu(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows

    # WHEN: Move to > Right top, from the context menu of its button
    ui.click("railButton_jsonl_dock", button=Qt.MouseButton.RightButton)
    menu = ui.object("toolWindowMenu")
    assert menu.property("visible") is True
    submenu_item = next(item for item in ui.all_items() if item.property("text") == "Move to" and item.isVisible())
    ui.click(submenu_item)
    # a popup takes clicks once it was laid out for a frame
    ui.grab()
    assert ui.item("moveTo_bottom_left").property("enabled") is False
    _shot(ui, "menu")
    ui.click("moveTo_right_top")

    # THEN: open in its new place, which closed the view that was open there
    assert tools.layout.slot_of("jsonl_dock") == Slot.RIGHT_TOP
    assert _buttons(ui, "right_top") == ["properties_dock", "jsonl_dock"]
    assert _host_of(ui, "jsonl_dock") == "right_top"
    assert not ui.shows("side_bottom")
    assert menu.property("visible") is False

    # WHEN: the menu of its header closes it
    ui.click("toolMore_jsonl_dock")
    ui.click("toolMenuToggle")

    # THEN
    assert not tools.isOpen("jsonl_dock")


def test_the_arrangement_and_the_sizes_are_remembered(make_ui):
    # GIVEN
    first = make_ui()
    first.app.toolWindows.move("logs_dock", "left_top", 0)
    first.click("railButton_logs_dock")
    side = first.item("side_left")
    width = side.width()

    # WHEN: the handle at the right of the left side is dragged
    edge = side.mapToScene(QPointF(side.width() + 2, side.height() / 2)).toPoint()
    first.drag(edge, edge + QPoint(60, 0))

    # THEN: the places of the side keep the new width
    assert abs(side.width() - (width + 60)) <= 1
    sizes = first.app.toolWindows.layout.sizes
    assert sizes[Slot.LEFT_TOP][0] == sizes[Slot.LEFT_BOTTOM][0] == round(side.width())
    stored = json.loads(QSettings().value(LAYOUT_KEY))
    assert stored["slots"]["left_top"] == ["logs_dock", "devices_dock"]

    # WHEN: the app starts again
    second = make_ui()

    # THEN: as it was
    assert _buttons(second, "left_top") == ["logs_dock", "devices_dock"]
    assert second.app.toolWindows.isOpen("logs_dock")
    assert not second.app.toolWindows.isOpen("devices_dock")
    assert abs(second.item("side_left").width() - side.width()) <= 1


def test_the_view_menu_opens_views_hides_the_rails_and_restores_the_layout(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows
    tools.move("files_dock", "right_top", -1)

    # the entries of the tool windows are checked while their views are open
    ui.click("menubar_view")
    assert ui.item("menu_tool.devices_dock").property("checked") is True
    assert ui.item("menu_tool.devices_dock").property("shortcutText") == "Alt+1"
    assert ui.item("menu_tool.logs_dock").property("checked") is False
    ui.click("menu_tool.logs_dock")
    assert tools.isOpen("logs_dock")

    # WHEN: the bars are hidden
    ui.click("menubar_view")
    ui.click("menu_rails")

    # THEN: the rails go, and stay gone after a restart
    assert not ui.shows("rail_left") and not ui.shows("rail_bottom")
    assert QSettings().value(SHOW_RAILS_KEY, type=bool) is False
    assert ui.item("toolSplit").mapToScene(QPointF(0, 0)).x() == 0
    assert not make_ui().shows("rail_left")

    # WHEN: Restore default layout
    ui.click("menubar_view")
    ui.click("menu_layout.reset")

    # THEN: every view in its first place, open as at first (the rails stay hidden: that's a view setting)
    assert _buttons(ui, "left_bottom") == ["files_dock"]
    assert tools.layout.open == {"devices_dock", "files_dock", "jsonl_dock"}
    assert tools.layout.sizes == {}


def test_a_shortcut_of_the_view_menu_opens_a_view(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows

    # Alt+5 is the fifth view of the View menu: Page JSONL
    ui.key(Qt.Key.Key_5, Qt.KeyboardModifier.AltModifier)
    assert tools.isOpen("page_jsonl_dock")
    assert not tools.isOpen("jsonl_dock")
    ui.key(Qt.Key.Key_5, Qt.KeyboardModifier.AltModifier)
    assert not tools.isOpen("page_jsonl_dock")


def test_parts_hear_when_their_view_can_be_seen(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows
    seen: list[tuple[str, bool]] = []
    tools.viewVisible.connect(lambda name, visible: seen.append((name, visible)))
    assert tools.isVisible("devices_dock")
    assert not tools.isVisible("live_device_dock")

    ui.click("railButton_live_device_dock")
    assert seen == [("live_device_dock", True)]
    assert tools.isVisible("live_device_dock")

    ui.click("railButton_live_device_dock")
    assert seen == [("live_device_dock", True), ("live_device_dock", False)]


def test_a_part_provides_its_view(make_ui, tmp_path):
    ui = make_ui()
    view = tmp_path / "LogsView.qml"
    view.write_text(
        "import QtQuick\n"
        "Rectangle {\n"
        "    required property QtObject app\n"
        '    objectName: "providedLogs"\n'
        "    property string dir: app.configDir\n"
        "    implicitHeight: 50\n"
        "}\n"
    )

    ui.app.toolWindows.provide("logs_dock", QUrl.fromLocalFile(str(view)))
    assert ui.find("providedLogs") is None
    ui.click("railButton_logs_dock")

    provided = ui.item("providedLogs")
    assert provided.property("dir") == ui.app.configDir
    # it fills the view below the header
    body = ui.item("toolView_logs_dock")
    assert provided.width() == body.width()
    assert ui.find("toolPlaceholder_logs_dock") is None


def test_a_view_that_shows_takes_what_a_part_provides(make_ui, tmp_path):
    ui = make_ui()
    view = tmp_path / "FilesView.qml"
    view.write_text('import QtQuick\nItem {\n    required property QtObject app\n    objectName: "providedFiles"\n}\n')
    assert ui.shows("partScope_files")

    # WHEN: provided while the view shows the stub of its part
    ui.app.toolWindows.provide("files_dock", QUrl.fromLocalFile(str(view)))

    # THEN: the part's view takes its place
    assert ui.item("providedFiles").isVisible()
    assert ui.find("partScope_files") is None


def test_a_part_puts_buttons_into_the_header_of_its_view(make_ui):
    from openhasp_config_manager.gui.quick.window.tool_windows import HeaderAction

    ui = make_ui()
    tools, commands = ui.app.toolWindows, ui.app.commands
    ran = []
    on = {"pinned": False}
    commands.add("files.pin", lambda: on.update(pinned=not on["pinned"]), checked=lambda: on["pinned"], keys=["Ctrl+Shift+P"])
    tools.provide_actions("files_dock", [HeaderAction("files.pin", "pin", "Pin it")])

    # WHEN
    ui.click("toolAction_files.pin")

    # THEN: the command ran, and the button shows its state
    assert on["pinned"] and ui.item("toolAction_files.pin").property("checked") is True
    # a command of no menu entry has its own keys
    assert {"id": "files.pin", "sequence": "Ctrl+Shift+P"} in commands.shortcuts
    ui.key(Qt.Key.Key_P, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert not on["pinned"]

    # WHEN: the command goes
    commands.remove("files.pin")

    # THEN: its keys and its state go with it
    assert all(shortcut["id"] != "files.pin" for shortcut in commands.shortcuts)
    assert ui.item("toolAction_files.pin").property("enabled") is False
    assert ran == []


def test_the_window_keeps_room_for_the_open_views_and_the_rails(make_ui):
    ui = make_ui()
    ui.click("railButton_logs_dock")
    ui.click("railButton_properties_dock")

    # WHEN: made as small as it can be (the window manager keeps it from getting smaller, the offscreen platform doesn't)
    ui.window.resize(ui.window.minimumWidth(), ui.window.minimumHeight())
    ui.settle()

    # THEN: the sides don't cover the rails
    assert ui.window.minimumWidth() > 600
    right, side = ui.item("rail_right"), ui.item("side_right")
    bottom, middle = ui.item("rail_bottom"), ui.item("toolMiddle")
    assert side.mapToScene(QPointF(side.width(), 0)).x() <= right.mapToScene(QPointF(0, 0)).x()
    assert middle.mapToScene(QPointF(0, middle.height())).y() <= bottom.mapToScene(QPointF(0, 0)).y()

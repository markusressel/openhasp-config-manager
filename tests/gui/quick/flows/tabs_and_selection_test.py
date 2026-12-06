"""
Flows of the whole window: opening and switching tabs, and the selection of an object seen by every part. The widget
window checks the same in `main_window_test.py`, `device_tabs_test.py` and `source_editor_window_test.py`.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from tests.gui.quick.flows.conftest import shot
from tests.gui.quick.preview.helpers import middle, plate_point
from tests.gui.quick.shared.part_tabs_test import OTHER_DEVICE
from tests.helpers import DEVICE_DIR, TEST_DEVICE

LEFT = Qt.MouseButton.LeftButton
NONE = Qt.KeyboardModifier.NoModifier


def _file_rows(ui) -> list:
    return [row["name"] for _, row in ui.app.files.rows.rows]


def _device_row(ui, name: str) -> dict:
    return next(row for _, row in ui.app.devices.rows.rows if row["name"] == name)


def test_devices_open_tabs_and_the_views_follow_the_active_one(make_window):
    ui = make_window(open=None)

    # WHEN: a click on a device in the Devices view
    ui.click(f"device_{TEST_DEVICE}")
    ui.wait_until(lambda: ui.app.tabs.editor.session is not None)
    first = ui.app.tabs.editor

    # THEN: its tab, its files, its row
    assert ui.app.tabs.activeId == f"dev:{TEST_DEVICE}"
    assert "page.jsonl" in _file_rows(ui) and "other.jsonl" in _file_rows(ui)
    assert _device_row(ui, TEST_DEVICE)["active"] and not _device_row(ui, OTHER_DEVICE)["open"]
    assert ui.text("status_device") == TEST_DEVICE

    # WHEN: the other device opens
    ui.click(f"device_{OTHER_DEVICE}")
    ui.wait_until(lambda: ui.app.tabs.activeId == f"dev:{OTHER_DEVICE}" and ui.app.tabs.editor.session is not None)

    # THEN: everything follows the new tab
    assert ui.shows(f"tab_dev:{OTHER_DEVICE}") and ui.shows(f"tab_dev:{TEST_DEVICE}")
    assert "other.jsonl" not in _file_rows(ui)
    assert _device_row(ui, OTHER_DEVICE)["active"] and not _device_row(ui, TEST_DEVICE)["active"]
    assert ui.text("status_device") == OTHER_DEVICE
    assert ui.app.preview.view.editor is ui.app.tabs.editor

    # WHEN: a click on the tab of the first one
    loaded = []
    ui.app.tabs.deviceLoaded.connect(lambda name, _device: loaded.append(name))
    ui.click(f"tab_dev:{TEST_DEVICE}")

    # THEN: back, without loading again
    assert ui.app.tabs.activeId == f"dev:{TEST_DEVICE}"
    assert ui.app.tabs.editor is first and loaded == []
    assert "other.jsonl" in _file_rows(ui)
    assert ui.app.preview.view.editor is ui.app.tabs.editor
    ui.grab(shot("two_tabs"))


def test_a_selected_object_shows_in_every_part(ui, cfg_root):
    editor = ui.app.tabs.editor
    ui.app.commands.trigger("edit_mode")
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("split")
    ui.settle()
    title = next(obj for obj in editor.page_objects if obj.get("id") == 1)
    page = (cfg_root / DEVICE_DIR / "page.jsonl").resolve()

    # WHEN: a click on it in the preview
    QTest.mouseClick(ui.window, LEFT, NONE, plate_point(ui, *middle({**title, "w": 40, "h": 20})))
    ui.settle()

    # THEN: the properties, the code (its line), the Files tree (its file) and Page JSONL show it
    assert [obj is title for obj in editor.selected] == [True]
    assert ui.text("properties_name") == "p1b1"
    assert ui.app.code.current_file == page
    assert ui.app.code.current_editor.cursor_line_column[0] == 1
    assert ui.app.files.current == str(page)
    assert ui.app.properties.pageJsonl.firstSelected == 0
    ui.grab(shot("selection"))


def test_the_cursor_in_the_code_selects_its_object(ui, cfg_root):
    editor = ui.app.tabs.editor
    page = (cfg_root / DEVICE_DIR / "other.jsonl").resolve()
    # objects are selected in Edit mode only
    ui.app.commands.trigger("edit_mode")
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("split")
    # the empty line after it
    ui.app.code.open_file(page, 2)
    ui.settle()
    assert editor.page == 1

    # WHEN: the cursor goes up into the object
    ui.focus("textEdit")
    ui.key(Qt.Key.Key_Up)

    # THEN: its page shows, with it selected
    ui.wait_until(lambda: [obj.get("id") for obj in editor.selected] == [5])
    assert editor.page == 2


def test_each_tab_keeps_its_mode_and_selection_and_the_views_follow_the_switch(make_window):
    ui = make_window()
    first = ui.app.tabs.editor
    ui.app.commands.trigger("edit_mode")
    title = next(obj for obj in first.page_objects if obj.get("id") == 1)
    first.select([title])
    ui.settle()
    assert ui.app.toolWindows.isOpen("properties_dock") and ui.text("properties_name") == "p1b1"

    # WHEN: the other device opens (in Interact mode)
    ui.click(f"device_{OTHER_DEVICE}")
    ui.wait_until(lambda: ui.app.tabs.activeId == f"dev:{OTHER_DEVICE}" and ui.app.tabs.editor.session is not None)

    # THEN: the Properties view follows its mode, the Edit menu its state
    assert not ui.app.tabs.editor.edit_mode
    assert not ui.app.toolWindows.isOpen("properties_dock")
    assert not ui.app.commands.checkedMap["edit_mode"]
    assert not ui.app.commands.enabledMap["undo"]

    # WHEN: back
    ui.click(f"tab_dev:{TEST_DEVICE}")

    # THEN: its selection and mode, in every view
    assert ui.app.tabs.editor is first and [obj is title for obj in first.selected] == [True]
    assert ui.app.toolWindows.isOpen("properties_dock") and ui.text("properties_name") == "p1b1"
    assert ui.app.commands.checkedMap["edit_mode"]
    assert ui.app.files.current.endswith("page.jsonl")


def _click_title(ui):
    title = next(obj for obj in ui.app.tabs.editor.page_objects if obj.get("id") == 1)
    QTest.mouseClick(ui.window, LEFT, NONE, plate_point(ui, *middle({**title, "w": 40, "h": 20})))
    ui.settle()


def test_a_selection_opens_no_file_while_the_code_is_rendered_only_or_the_draft_has_changes(ui):
    ui.app.commands.trigger("edit_mode")
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("rendered")
    ui.settle()

    # WHEN: an object clicked while the Code view shows only what is rendered
    _click_title(ui)
    # THEN
    assert ui.app.code.open_files() == []

    # WHEN: clicked while the draft has changes (its lines are not those of the file)
    ui.app.code.setMode("split")
    ui.click("field_text")
    ui.key(Qt.Key.Key_End)
    ui.type("X")
    _click_title(ui)
    # THEN
    assert ui.app.code.open_files() == []


def test_a_selection_of_the_object_at_the_cursor_keeps_the_cursor_where_it_is(ui, cfg_root):
    page = (cfg_root / DEVICE_DIR / "page.jsonl").resolve()
    ui.app.commands.trigger("edit_mode")
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("split")
    ui.app.code.open_file(page, 1)
    ui.settle()
    ui.app.code.current_editor.go_to(1, 20)
    ui.settle()
    cursor = ui.app.code.current_editor.cursor_line_column
    assert cursor[1] > 1

    # WHEN: the object of the cursor is clicked in the preview
    _click_title(ui)

    # THEN: it is selected, the cursor stays in the middle of its line
    assert [obj.get("id") for obj in ui.app.tabs.editor.selected] == [1]
    assert ui.app.code.current_editor.cursor_line_column == cursor


def test_the_cursor_selects_nothing_in_a_text_that_differs_from_the_draft(ui, cfg_root):
    other = (cfg_root / DEVICE_DIR / "other.jsonl").resolve()
    editor = ui.app.tabs.editor
    ui.app.commands.trigger("edit_mode")
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("split")
    ui.app.code.open_file(other, 2)
    ui.settle()

    # WHEN: typed into the text, then the cursor goes up into the object
    ui.focus("textEdit")
    ui.type(" ")
    ui.key(Qt.Key.Key_Up)

    # THEN: its lines may not be those of the draft: nothing is selected, the page stays
    assert editor.selected == []
    assert editor.page == 1

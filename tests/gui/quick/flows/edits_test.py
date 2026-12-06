"""
Flows of the whole window: an edit through one part reaches every other one (the preview, the properties, the code,
Page JSONL, the marks of unsaved changes), and undo and redo work from each part. The widget window checks the same in
`page_layout_editor/` and `source_editor_window_test.py`.
"""

import json

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from tests.gui.quick.flows.conftest import shot
from tests.gui.quick.preview.helpers import middle, plate_point, same
from openhasp_config_manager.gui.quick.window.dialogs import YES
from tests.gui.quick.ui import MOUSE
from tests.helpers import DEVICE_DIR, TEST_DEVICE

LEFT = Qt.MouseButton.LeftButton
NONE = Qt.KeyboardModifier.NoModifier
CTRL = Qt.KeyboardModifier.ControlModifier
SHIFT = Qt.KeyboardModifier.ShiftModifier


def _title(editor):
    return next(obj for obj in editor.page_objects if obj.get("id") == 1)


def _click_object(ui, obj, size=(40, 20)):
    QTest.mouseClick(ui.window, LEFT, NONE, plate_point(ui, *middle({**obj, "w": size[0], "h": size[1]})))
    ui.settle()


def _rendered(ui) -> list:
    return [json.loads(line) for line in ui.app.code.rendered["text"].splitlines()]


def _dirty_marks(ui) -> dict:
    tab = dict(ui.app.tabs.model.rows)[f"dev:{TEST_DEVICE}"]
    return {
        "tab": tab["dirty"],
        "status": ui.shows("status_dirty"),
        "title": ui.app.shell.title.startswith("• "),
    }


def test_a_property_typed_in_reaches_every_part_and_undo_works_from_each(ui, cfg_root):
    editor = ui.app.tabs.editor
    page = (cfg_root / DEVICE_DIR / "page.jsonl").resolve()
    ui.app.commands.trigger("edit_mode")
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("split")
    ui.settle()
    _click_object(ui, _title(editor))
    assert ui.app.code.current_file == page

    # WHEN: a text typed into the properties
    ui.click("field_text")
    ui.key(Qt.Key.Key_End)
    ui.type("X")

    # THEN: the preview, the rendered code, Page JSONL and the marks of unsaved changes follow
    assert _title(editor)["text"] == "TitleX"
    assert _rendered(ui)[0]["text"] == "TitleX"
    assert '"TitleX"' in ui.app.properties.pageJsonl.text
    assert _dirty_marks(ui) == {"tab": True, "status": True, "title": True}
    ui.wait_until(lambda: ui.app.files.rows.rows and _files_row(ui, "page.jsonl")["tone"] != "text")
    # the text of the file stays as it is on disk until Save
    assert ui.app.code.buffer_of(page).text == page.read_text()
    ui.grab(shot("property_typed"))

    # WHEN: Ctrl+Z while the field has the focus: the draft (a text field keeps no undo of its own)
    ui.key(Qt.Key.Key_Z, CTRL)
    # THEN
    assert _title(editor)["text"] == "Title"
    assert ui.item("field_text").property("text") == "Title"
    assert _dirty_marks(ui) == {"tab": False, "status": False, "title": False}

    # WHEN: redo from the preview (the canvas has the focus)
    ui.focus("plateCanvas")
    ui.key(Qt.Key.Key_Y, CTRL)
    assert _title(editor)["text"] == "TitleX"

    # WHEN: undo from the Files tree, and from the Edit menu with the Devices view focused
    ui.focus(ui.item("partScope_files"))
    ui.key(Qt.Key.Key_Z, CTRL)
    assert _title(editor)["text"] == "Title"
    ui.focus(ui.item("partScope_devices"))
    ui.app.commands.trigger("redo")
    assert _title(editor)["text"] == "TitleX"


def _files_row(ui, name: str) -> dict:
    return next(row for _, row in ui.app.files.rows.rows if row["name"] == name)


def test_a_drag_in_the_preview_reaches_the_properties_and_the_code(ui):
    editor = ui.app.tabs.editor
    ui.app.commands.trigger("edit_mode")
    editor.set_snap(False)
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("rendered")
    ui.app.code.open_file(editor.session.components[0].path, 1)
    ui.settle()
    title = _title(editor)
    _click_object(ui, title)
    start = plate_point(ui, title["x"] + 20, title["y"] + 10)

    # WHEN: dragged 40 pixels to the right
    ui.drag(start, plate_point(ui, title["x"] + 60, title["y"] + 10))

    # THEN
    x = same(editor, title)["x"]
    assert abs(x - 50) <= 1
    assert ui.item("field_x").property("value") == x
    assert _rendered(ui)[0]["x"] == x
    assert f'"x":{x},' in ui.app.properties.pageJsonl.text


def test_an_object_of_the_picker_goes_into_the_file_chosen_in_files(ui, cfg_root):
    editor = ui.app.tabs.editor
    ui.app.commands.trigger("edit_mode")
    ui.settle()
    other = (cfg_root / DEVICE_DIR / "other.jsonl").resolve()

    # WHEN: "Add new objects here" in the context menu of other.jsonl
    row = ui.item("fileRow_other.jsonl")
    ui.click(row, Qt.MouseButton.RightButton)
    ui.click("fileMenu_target")
    # THEN: it is the target
    assert editor.target_component == str(other)
    assert _files_row(ui, "other.jsonl")["bold"]

    # WHEN: a label from the picker
    count = len(editor.page_objects)
    ui.click("addObject_label")

    # THEN: in other.jsonl, on the page shown, selected
    assert len(editor.page_objects) == count + 1
    [added] = editor.selected
    assert editor.session.component_of(added).path.resolve() == other
    assert added["page"] == editor.page
    assert ui.text("properties_name").endswith(f"b{added['id']}")


def test_the_keys_of_the_edit_menu_go_to_the_part_with_the_focus(ui):
    editor = ui.app.tabs.editor
    ui.app.commands.trigger("edit_mode")
    ui.settle()
    title = _title(editor)
    _click_object(ui, title)
    count = len(editor.page_objects)

    # WHEN: Ctrl+D with the focus in the preview
    assert ui.app.shell.focusPart == "preview"
    ui.key(Qt.Key.Key_D, CTRL)
    # THEN: the object is duplicated
    assert len(editor.page_objects) == count + 1

    # WHEN: Delete with the focus in the preview removes the selection (the duplicate), after asking
    ui.app.asker.answers = [YES]
    ui.key(Qt.Key.Key_Delete)
    assert len(editor.page_objects) == count
    assert ui.app.asker.titles == ["Remove object"]

    # WHEN: a click into a property field, then Delete: the field takes it, the object stays
    _click_object(ui, _title(editor))
    ui.click("field_text")
    assert ui.app.shell.focusPart == "properties"
    ui.key(Qt.Key.Key_Home)
    ui.key(Qt.Key.Key_Delete)
    assert len(editor.page_objects) == count
    assert _title(editor)["text"] == "itle"

    # WHEN: a click on the plate gives the preview the focus again
    _click_object(ui, _title(editor))
    assert ui.app.shell.focusPart == "preview"


def test_a_mouse_click_into_a_view_gives_it_the_edit_menu(ui):
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("split")
    ui.app.code.open_file(ui.app.tabs.editor.session.components[0].path, 1)
    ui.settle()

    for target, part in [("textEdit", "code"), ("fileRow_page.jsonl", "files"), ("plateCanvas", "preview")]:
        item = ui.item(target)
        ui.wait_reachable(item)
        MOUSE.mouseClick(ui.window, LEFT, NONE, ui.center(item))
        ui.settle()
        assert ui.app.shell.focusPart == part, target


ON_TAB = (
    '{"page": 3, "id": 1, "obj": "tabview", "x": 20, "y": 20, "w": 400, "h": 280}\n'
    '{"page": 3, "id": 2, "obj": "tab", "parentid": 1, "text": "One"}\n'
    '{"page": 3, "id": 3, "obj": "btn", "x": 40, "y": 40, "w": 100, "h": 50, "parentid": 2, "text": "On tab"}\n'
)


def test_a_drag_of_an_object_on_a_tab_writes_its_position_relative_to_the_tab(make_window, cfg_root):
    other = cfg_root / DEVICE_DIR / "other.jsonl"
    other.write_text(other.read_text() + ON_TAB)
    ui = make_window()
    editor = ui.app.tabs.editor
    editor.goToPage(3)
    ui.app.commands.trigger("edit_mode")
    editor.set_snap(False)
    ui.settle()
    # the button is in the content of the tab, under the buttons of the tabview (62 pixels high)
    start = plate_point(ui, 20 + 40 + 10, 20 + 62 + 40 + 10)

    # WHEN: dragged 40 pixels of the plate to the right
    ui.drag(start, plate_point(ui, 20 + 40 + 10 + 40, 20 + 62 + 40 + 10))

    # THEN: the button was selected and moved, x relative to the tab; the tabview stays
    assert [obj.get("id") for obj in editor.selected] == [3]
    session = editor.session
    [button] = [obj for obj in editor.page_objects if obj.get("id") == 3]
    [tabview] = [obj for obj in editor.page_objects if obj.get("id") == 1]
    assert abs(session.source_of(button)["x"] - 80) <= 1
    assert session.source_of(button)["y"] == 40
    assert session.source_of(tabview)["x"] == 20

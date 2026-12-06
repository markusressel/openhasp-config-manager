"""
Flows of the whole window: "Edit the part" from the properties, the Files tree and the code opens a part tab that works,
and a part that no page includes is shown on its own. The widget window checks the same in `part_tabs_test.py` and
`source_editor_window_test.py`.
"""

from PyQt6.QtCore import QObject, QPointF, Qt
from PyQt6.QtTest import QTest

from tests.gui.quick.flows.conftest import shot
from tests.gui.quick.preview.helpers import middle, plate_point
from tests.helpers import DEVICE_DIR, TEST_DEVICE

LEFT = Qt.MouseButton.LeftButton
RIGHT = Qt.MouseButton.RightButton
NONE = Qt.KeyboardModifier.NoModifier
CTRL = Qt.KeyboardModifier.ControlModifier
PART_TAB = f"part:{TEST_DEVICE}:common/parts/tile.jsonl"


def _object(editor, obj_id: int):
    return next(obj for obj in editor.page_objects if obj.get("id") == obj_id)


def _texts(editor) -> dict:
    return {obj["id"]: obj.get("text") for obj in editor.page_objects if obj.get("obj") == "btn"}


def _check_the_part_tab_works(ui, tile):
    """In the part tab: the bar, an edit of the instance reaches every instance, undo is about the part."""
    tabs = ui.app.tabs
    assert tabs.activeId.startswith(f"part:{TEST_DEVICE}:")
    editor = tabs.editor
    assert editor.partBar["shown"] and ui.shows("partModeBar")
    if not editor.edit_mode:
        ui.app.commands.trigger("edit_mode")
    editor.select([_object(editor, 20)])
    ui.settle()
    assert ui.text("properties_name") == "p1b20"

    # WHEN: the size of the button typed into the properties
    ui.click("field_w")
    ui.key(Qt.Key.Key_A, CTRL)
    ui.type("70")
    ui.key(Qt.Key.Key_Return)

    # THEN: both instances follow, the part file is the changed one
    widths = {obj["id"]: obj["w"] for obj in editor.page_objects if obj.get("obj") == "btn"}
    assert widths == {20: 70, 30: 70}
    assert editor.dirty
    assert [change.component.path.resolve() for change in editor.session.changes()] == [tile.resolve()]
    ui.grab(shot("part_tab"))

    # WHEN: undo from the preview
    ui.focus("plateCanvas")
    ui.key(Qt.Key.Key_Z, CTRL)
    assert {obj["id"]: obj["w"] for obj in editor.page_objects if obj.get("obj") == "btn"} == {20: 60, 30: 60}

    # WHEN: Done in the bar of the part
    editor.partDone()
    ui.settle()
    assert tabs.activeId == f"dev:{TEST_DEVICE}"


def test_edit_the_part_from_the_properties(ui, cfg_root):
    editor = ui.app.tabs.editor
    ui.app.commands.trigger("edit_mode")
    ui.settle()
    button = _object(editor, 20)
    QTest.mouseClick(ui.window, LEFT, NONE, plate_point(ui, *middle(button)))
    ui.settle()
    assert ui.shows("properties_editPart")

    ui.click("properties_editPart")

    _check_the_part_tab_works(ui, cfg_root / "common" / "parts" / "tile.jsonl")


def test_edit_the_part_from_the_files(ui, cfg_root):
    ui.click("fileRow_tile.jsonl", RIGHT)
    ui.click("fileMenu_edit_part")

    _check_the_part_tab_works(ui, cfg_root / "common" / "parts" / "tile.jsonl")


def test_edit_the_part_from_the_code(ui, cfg_root):
    tile = cfg_root / "common" / "parts" / "tile.jsonl"
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("split")
    ui.app.code.open_file(tile.resolve(), 1)
    ui.settle()

    ui.click("textEdit", RIGHT, at=QPointF(20, 5))
    menu = next(
        found
        for item in ui.all_items()
        if (found := item.findChild(QObject, "editorMenu", Qt.FindChildOption.FindDirectChildrenOnly)) is not None
    )
    ui.wait_until(lambda: menu.property("opened"))
    ui.click("editPartItem")

    _check_the_part_tab_works(ui, tile)


def test_a_part_that_no_page_includes_is_shown_on_its_own(ui, cfg_root):
    card = cfg_root / DEVICE_DIR / "card.jsonl"
    # it is run by no startup script: hidden until all files show
    ui.click("toolAction_files.show_all")
    ui.click("fileRow_card.jsonl", RIGHT)
    ui.click("fileMenu_edit_part")

    tabs = ui.app.tabs
    assert tabs.activeId == f"part:{TEST_DEVICE}:{DEVICE_DIR}/card.jsonl"
    editor = tabs.editor
    assert editor.partBar["alone"]
    assert [obj.get("text") for obj in editor.page_objects] == ["card"]
    assert ui.app.toolWindows is not None and ui.shows("plateCanvas")

    # WHEN: its text changed and saved from the Files buttons (a part tab opens in Edit mode)
    assert editor.edit_mode
    editor.select(editor.page_objects)
    ui.click("field_text")
    ui.key(Qt.Key.Key_End)
    ui.type("s")
    ui.click("fileButton_save")

    # THEN: only the part is written
    assert '"cards"' in card.read_text()
    assert not editor.dirty
    ui.grab(shot("part_alone"))


def test_the_files_tree_marks_the_file_of_the_part_tab_as_the_widget_window_does(ui, cfg_root):
    page = str((cfg_root / DEVICE_DIR / "page.jsonl").resolve())
    editor = ui.app.tabs.editor
    ui.app.commands.trigger("edit_mode")
    QTest.mouseClick(ui.window, LEFT, NONE, plate_point(ui, *middle(_object(editor, 20))))
    ui.settle()
    assert ui.app.files.current == page

    # WHEN: the part tab opens, nothing selected in it
    ui.click("properties_editPart")
    part = ui.app.tabs.editor
    assert ui.app.tabs.activeId == PART_TAB and part.selected == []

    # THEN: no file is marked, not the one the tab of the pages had selected
    assert ui.app.files.current == ""

    # WHEN: an object of the instance is selected
    QTest.mouseClick(ui.window, LEFT, NONE, plate_point(ui, *middle(_object(part, 20))))
    ui.settle()
    # THEN: the file it is in on the page, the one that includes the part (the widget window marks the same)
    assert [obj.get("id") for obj in part.selected] == [20]
    assert ui.app.files.current == page

    # WHEN: back to the pages, and a file clicked there
    ui.click(f"tab_dev:{TEST_DEVICE}")
    assert ui.app.files.current == page
    ui.click("fileRow_other.jsonl")
    # THEN: the part tab shows its own file again, not the one clicked in the other tab
    ui.click(f"tab_{PART_TAB}")
    assert ui.app.files.current == page

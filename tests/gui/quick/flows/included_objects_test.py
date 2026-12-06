"""
Flows of the whole window with the included objects of a page (the instances of `tile.jsonl` on page 1 of the test
device), outside of part mode: the keys of the actions leave them alone and say why, and Live preview sends them and
deletes the instances that an edit of the `for` of the `!include` removes. The widget window checks the same in
`page_layout_editor/includes_test.py`.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtTest import QTest

from tests.gui.quick.preview.helpers import middle, plate_point
from tests.helpers import TEST_DEVICE

NONE = Qt.KeyboardModifier.NoModifier
CTRL = Qt.KeyboardModifier.ControlModifier


def _object(editor, obj_id: int):
    return next(obj for obj in editor.page_objects if obj.get("id") == obj_id)


def _select_by_click(ui, obj_id: int):
    """Edit mode on, and a click on the object on the plate: the preview has the focus."""
    editor = ui.app.tabs.editor
    if not editor.edit_mode:
        ui.app.commands.trigger("edit_mode")
        ui.settle()
    QTest.mouseClick(ui.window, Qt.MouseButton.LeftButton, NONE, plate_point(ui, *middle(_object(editor, obj_id))))
    ui.settle()
    assert [obj.get("id") for obj in editor.selected] == [obj_id]


def test_the_keys_of_the_actions_leave_an_included_object_alone_and_say_why(ui):
    editor = ui.app.tabs.editor
    QGuiApplication.clipboard().setText("nothing")
    _select_by_click(ui, 20)
    assert ui.app.shell.focusPart == "preview"
    objects = [dict(obj) for obj in editor.page_objects]

    # WHEN: nudged with an arrow
    ui.key(Qt.Key.Key_Right)

    # THEN: not moved; why shows next to it and in the status bar
    message = ui.app.preview.view.message
    assert message["shown"]
    assert message["text"].startswith("p1b20 can't be changed here:\nIt is included from common/parts/tile.jsonl:1")
    assert ui.text("status_operation") == (
        "Moving p1b20 failed: an !include puts it into the file: change it in the part, or the vars of the !include"
    )

    # WHEN: duplicated, copied, removed with the keys
    for key, modifiers, action in [
        (Qt.Key.Key_D, CTRL, "Duplicating"),
        (Qt.Key.Key_C, CTRL, "Copying"),
        (Qt.Key.Key_Delete, NONE, "Removing"),
    ]:
        ui.key(key, modifiers)

        # THEN: each is refused and says why
        assert ui.text("status_operation").startswith(f"{action} p1b20 failed: an !include puts it into the file")

    # THEN: nothing changed, nothing was asked, nothing copied
    assert [dict(obj) for obj in editor.page_objects] == objects
    assert ui.app.asker.titles == []
    assert QGuiApplication.clipboard().text() == "nothing"
    assert editor.session.is_dirty is False
    assert not editor.undoAction["enabled"]
    # the properties offer no Remove or Duplicate for it
    assert not ui.shows("properties_remove") and not ui.shows("properties_duplicate")


def test_live_preview_sends_the_included_objects_and_deletes_the_removed_instances(ui, sent):
    # WHEN: Live preview on
    ui.click("livePreview")

    # THEN: the included objects go to the plate with the others
    ui.wait_until(lambda: ("set_page", 1) in sent.calls(TEST_DEVICE))
    sent_ids = {call[1].get("id") for call in sent.calls(TEST_DEVICE) if call[0] == "jsonl" and call[1].get("page") == 1}
    assert {1, 20, 21, 30, 31} <= sent_ids

    # WHEN: the for of the !include typed in the properties, without the instance of 30
    _select_by_click(ui, 20)
    ui.wait_until(lambda: not ui.app.tabs.editor.busy.busy)
    sent.clear()
    ui.click("for.id")
    ui.key(Qt.Key.Key_A, CTRL)
    ui.type("[20]")

    # THEN: its objects are deleted on the plate, nothing else is sent
    ui.wait_until(lambda: len(sent.calls(TEST_DEVICE)) == 2)
    assert sorted(sent.calls(TEST_DEVICE)) == [("delete_object_id", 1, 30), ("delete_object_id", 1, 31)]
    assert {obj.get("id") for obj in ui.app.tabs.editor.page_objects} == {1, 20, 21}

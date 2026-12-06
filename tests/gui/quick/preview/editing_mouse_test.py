"""
Editing with the mouse and keys in the preview in Qt Quick, what the backend tests (`tests/gui/quick/shared/editing_test.py`)
can't show: a locked object refuses a drag with the forbidden cursor and a message next to it, which the next click
takes away, and Paste goes where the mouse is. Ported from `tests/gui/page_layout_editor/editing_test.py`
(`TestLockedPosition`, `TestCopyPaste`).
"""

from pathlib import Path

import pytest
from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtTest import QTest

from tests.gui.quick.support.editor_files import EDITOR_JSONL
from tests.gui.quick.preview.helpers import plate_point
from tests.gui.quick.shared.helpers import page_object
from tests.helpers import DEVICE_DIR, copy_test_config

CTRL = Qt.KeyboardModifier.ControlModifier
LOCKED_MESSAGE = (
    "p9b2 can't be moved:\nx is a percentage: 10%\n"
    "To move it, use pixels for x/y in the properties: this replaces the template or percentage."
)


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    """A copy of the test config whose device loads its home page and `editor.jsonl` (pages 1 and 9)."""
    return copy_test_config(
        tmp_path,
        {
            f"{DEVICE_DIR}/editor.jsonl": EDITOR_JSONL,
            f"{DEVICE_DIR}/boot.cmd": "run L:/home_page.jsonl\nrun L:/editor.jsonl\n",
        },
    )


@pytest.fixture
def editor(ui):
    """The editor of the test device on page 9, in Edit mode."""
    editor = ui.app.tabs.editor
    editor.goToPage(9)
    ui.click("previewButton_edit_mode")
    assert editor.edit_mode
    return editor


def _lock(ui, editor, obj_id: int):
    """:return: the object, its `x` a percentage"""
    editor.session.set_source_value(page_object(editor, obj_id), "x", "10%")
    ui.settle()
    return page_object(editor, obj_id)


def test_dragging_a_locked_object_reports_it_once_and_shows_it_is_not_allowed(ui, editor):
    # GIVEN
    obj = _lock(ui, editor, 2)
    failures = []
    editor.status.failed.connect(lambda *args: failures.append(args))
    canvas = ui.item("plateCanvas")
    start = plate_point(ui, obj["x"] + 5, obj.get("y", 0) + 5)
    cursors = []

    # WHEN
    ui.drag(start, start + QPointF(60, 0).toPoint(), steps=3, halfway=lambda: cursors.append(canvas.cursor().shape()))

    # THEN: said once, next to the object (inside the preview), with the forbidden cursor while dragging
    assert [description for description, _ in failures] == ["Moving p9b2"]
    assert cursors == [Qt.CursorShape.ForbiddenCursor]
    assert canvas.cursor().shape() != Qt.CursorShape.ForbiddenCursor
    assert ui.shows("objectMessage") and ui.text("objectMessage_text") == LOCKED_MESSAGE
    message, stage = ui.item("objectMessage"), ui.item("objectMessage").parentItem()
    assert 0 <= message.x() and message.x() + message.width() <= stage.width()
    assert 0 <= message.y() and message.y() + message.height() <= stage.height()
    assert editor.session.source_of(page_object(editor, 2))["x"] == "10%"


def test_nudging_a_locked_object_explains_it_until_the_next_click(ui, editor):
    # GIVEN
    obj = _lock(ui, editor, 2)
    editor.select([obj])
    ui.focus("plateCanvas")

    # WHEN
    ui.key(Qt.Key.Key_Right)
    shown = ui.shows("objectMessage")
    ui.click("plateCanvas", at=QPointF(5, 5))

    # THEN
    assert shown
    assert not ui.shows("objectMessage")
    assert editor.session.source_of(page_object(editor, 2))["x"] == "10%"


def test_paste_goes_where_the_mouse_is(ui, editor):
    # GIVEN: an object copied
    editor.select([page_object(editor, 1)])
    ui.focus("plateCanvas")
    ui.key(Qt.Key.Key_C, CTRL)

    # WHEN: on another page, with the mouse over the plate (without snapping to the grid)
    editor.set_snap(False)
    editor.goToPage(1)
    ui.focus("plateCanvas")
    QTest.mouseMove(ui.window, plate_point(ui, 200, 100))
    ui.settle()
    ui.key(Qt.Key.Key_V, CTRL)

    # THEN
    # (give or take the rounding to points of the window)
    pasted = editor.working_objects[editor.target_component][-1]
    assert (pasted["page"], pasted["text"]) == (1, "A")
    tolerance = 1 / ui.app.preview.view.zoom
    assert abs(pasted["x"] - 200) <= tolerance and abs(pasted["y"] - 100) <= tolerance

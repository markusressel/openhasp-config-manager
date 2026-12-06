"""
The find bar and the gutter of the Code view, by keyboard and mouse: Esc takes the marks of the matches away, and a
click on a row of the gutter without a fold folds nothing. The ports of the parts of
`tests/gui/source_editor_test.py::TestMarkersAndOptions::test_find_bar_searches_the_current_tab` and
`tests/gui/code_editor/view_test.py::TestFolding::test_clicking_the_gutter` that `code_view_test.py` doesn't check.
"""

from PyQt6.QtCore import QPointF, Qt

from tests.gui.quick.ui import MOUSE
from tests.helpers import DEVICE_DIR

CTRL = Qt.KeyboardModifier.ControlModifier


def _open(ui, path, line: int = 1):
    ui.app.code.setMode("source")
    assert ui.app.code.open_file(path, line)
    ui.settle()
    return ui.app.code.editor_of(path)


def _matches(editor) -> int:
    return len([mark for mark in editor.marks if mark["kind"] == "match"])


def test_the_marks_of_the_matches_go_with_the_find_bar(ui, page):
    editor = _open(ui, page)
    ui.focus("textEdit")

    # WHEN: Ctrl+F, a word that is on every line
    ui.key(Qt.Key.Key_F, CTRL)
    ui.wait_until(lambda: ui.item("findField").property("activeFocus"))
    ui.type("page")

    # THEN: each is marked
    assert _matches(editor) >= 3

    # WHEN: Esc
    ui.key(Qt.Key.Key_Escape)

    # THEN: the marks are gone
    assert not ui.app.code.find["open"]
    assert _matches(editor) == 0


def test_a_click_on_the_gutter_folds_only_a_row_with_a_fold(ui, cfg_root):
    path = cfg_root / DEVICE_DIR / "multi.jsonl"
    path.write_text('{\n  "page": 1,\n  "id": 5,\n  "obj": "btn"\n}\n{"page": 1, "id": 6}\n')
    editor = _open(ui, path, 6)

    # WHEN: the row of a line that is in no object that can be folded (line 6 is one line)
    row = ui.item("gutterLine_6")
    ui.click(row, at=QPointF(row.width() / 2, row.height() / 2))

    # THEN: nothing is folded
    assert not editor.is_folded(1) and not editor.is_folded(6)
    assert ui.item("textEdit").property("text") == path.read_text()

    # WHEN: below the last line
    gutter_bottom = row.mapToScene(QPointF(row.width() / 2, row.height() * 3)).toPoint()
    ui.grab()
    MOUSE.mouseClick(ui.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, gutter_bottom)
    ui.settle()

    # THEN: still nothing
    assert ui.item("textEdit").property("text") == path.read_text()

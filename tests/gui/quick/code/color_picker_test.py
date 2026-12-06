"""
Ctrl+click on a color string of the Code view opens the color picker of `Ohcm.Controls` at it, which edits the string: the
port of the widget window's `TestColorPicker` (`tests/gui/code_editor/colors_test.py`).
"""

from pathlib import Path

from PyQt6.QtCore import QObject, QPointF, Qt

from openhasp_config_manager.gui.quick.colors import color_text
from tests.gui.quick.code.helpers import make_editor
from tests.gui.quick.ui import MOUSE
from tests.helpers import DEVICE_DIR

TEXT = '{"page": 1, "id": 0, "bg_color": "#0D0F14", "radius": 1}\n'


def _middle(editor, position: int):
    """:return: the middle of the character at a position of the file (no folds), in the coordinates of the text"""
    rect = editor.view.rectangle(position)
    after = editor.view.rectangle(position + 1)
    return (rect.left() + after.left()) / 2, rect.center().y()


def _popup(ui, name: str):
    """A popup of the editor (a QObject child of an item, not of the window: the picker is made by a `Loader`)."""
    for item in ui.all_items():
        found = item.findChild(QObject, name, Qt.FindChildOption.FindDirectChildrenOnly)
        if found is not None:
            return found
    raise AssertionError(f"no popup named {name!r}")


def _picker(ui):
    return _popup(ui, "colorPicker")


def test_the_color_string_under_the_mouse(qapp):
    typist = make_editor('{"c": "#0D0F14", "d": 1}')
    assert typist.editor.color_at(len('{"c": "#0D')) == (6, 15)
    assert typist.editor.color_at(len('{"c')) is None


def test_the_quotes_and_the_style_of_the_color_are_kept(qapp):
    typist = make_editor("color: '#0d0f14'", path=Path("/cfg/common/vars.yaml"))
    editor = typist.editor
    assert editor.ctrlClicked(*_middle(editor, len("color: '#0")))
    assert editor.colorEdit["shown"] and editor.colorEdit["text"] == "#0d0f14"

    editor.pickColor(color_text(editor.colorEdit["text"], 1, 2, 255, 255))
    assert editor.text == "color: '#0102ff'"
    # an alpha other than 255 makes it #AARRGGBB, and back
    editor.pickColor(color_text("#0d0f14", 1, 2, 255, 128))
    assert editor.text == "color: '#800102ff'"
    editor.pickColor(color_text("#0d0f14", 1, 2, 255, 255))
    assert editor.text == "color: '#0102ff'"

    # closed: the changes are one step to undo
    editor.endColorEdit()
    editor.undo()
    assert editor.text == "color: '#0d0f14'"
    assert not editor.can_undo


def test_ctrl_click_opens_the_picker_and_it_edits_the_text(ui, cfg_root):
    # GIVEN
    path = cfg_root / DEVICE_DIR / "colors.jsonl"
    path.write_text(TEXT)
    ui.app.code.setMode("source")
    ui.app.code.open_file(path)
    ui.settle()
    editor = ui.app.code.editor_of(path)
    x, y = _middle(editor, TEXT.index("#0D") + 2)
    point = ui.item("textEdit").mapToScene(QPointF(x, y)).toPoint()

    # WHEN: Ctrl+click on the color
    MOUSE.mouseClick(ui.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier, point)
    picker = _picker(ui)
    ui.wait_until(lambda: picker.property("opened"))

    # THEN: the keys go to the picker; a step of the hue changes the color, written like the one before
    assert ui.item("colorPicker_square").hasActiveFocus()
    ui.key(Qt.Key.Key_Tab)
    ui.key(Qt.Key.Key_Right)
    ui.key(Qt.Key.Key_Right)
    changed = editor.text
    assert changed != TEXT and changed.startswith('{"page": 1, "id": 0, "bg_color": "#') and changed.endswith('", "radius": 1}\n')
    color = changed[len('{"page": 1, "id": 0, "bg_color": "') : -len('", "radius": 1}\n')]
    assert len(color) == 7 and color == color.upper()

    # WHEN: the text of the picker is typed into
    ui.focus("colorPicker_text")
    ui.key(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    ui.type("#336699")
    # THEN: the text follows; what is no color yet changes nothing
    assert '"bg_color": "#336699"' in editor.text
    ui.key(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    ui.type("#33")
    assert '"bg_color": "#336699"' in editor.text

    # WHEN: Enter closes it
    ui.key(Qt.Key.Key_Return)
    ui.wait_until(lambda: not picker.property("visible"))

    # THEN: the text has the focus again, and the changes of the picker are one step to undo
    ui.wait_until(lambda: ui.item("textEdit").hasActiveFocus())
    assert not editor.colorEdit["shown"]
    ui.app.code.edit("undo")
    assert editor.text == TEXT


def test_esc_goes_back_to_the_color_from_before(ui, cfg_root):
    path = cfg_root / DEVICE_DIR / "colors.jsonl"
    path.write_text(TEXT)
    ui.app.code.setMode("source")
    ui.app.code.open_file(path)
    ui.settle()
    editor = ui.app.code.editor_of(path)
    x, y = _middle(editor, TEXT.index("#0D") + 2)
    point = ui.item("textEdit").mapToScene(QPointF(x, y)).toPoint()
    MOUSE.mouseClick(ui.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier, point)
    picker = _picker(ui)
    ui.wait_until(lambda: picker.property("opened"))
    ui.key(Qt.Key.Key_Up)
    assert editor.text != TEXT

    ui.key(Qt.Key.Key_Escape)

    ui.wait_until(lambda: not picker.property("visible"))
    assert editor.text == TEXT
    # nothing is left to undo, the file is as on disk
    assert not editor.can_undo
    assert not ui.app.code.buffer_of(path).is_dirty


def test_edit_color_of_the_context_menu(ui, cfg_root):
    path = cfg_root / DEVICE_DIR / "colors.jsonl"
    path.write_text(TEXT)
    ui.app.code.setMode("source")
    ui.app.code.open_file(path)
    ui.settle()
    editor = ui.app.code.editor_of(path)
    edit = ui.item("textEdit")

    # not on a color: no entry for it
    ui.click(edit, button=Qt.MouseButton.RightButton, at=QPointF(*_middle(editor, 3)))
    menu = _popup(ui, "editorMenu")
    ui.wait_until(lambda: menu.property("opened"))
    assert not ui.item("editColorItem").isVisible()
    ui.key(Qt.Key.Key_Escape)
    ui.wait_until(lambda: not menu.property("visible"))

    # on a color
    ui.click(edit, button=Qt.MouseButton.RightButton, at=QPointF(*_middle(editor, TEXT.index("#0D") + 2)))
    ui.wait_until(lambda: menu.property("opened"))
    ui.click("editColorItem")

    picker = _picker(ui)
    ui.wait_until(lambda: picker.property("opened") and not menu.property("visible"))
    assert ui.item("colorPicker_square").hasActiveFocus()

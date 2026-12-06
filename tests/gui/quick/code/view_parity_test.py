"""
What the widget editor's tests (`tests/gui/code_editor/`, `tests/gui/source_editor_test.py`) check of what shows, in the
Code view of the Qt Quick window: the swatches and the line of the cursor as painted, the card of the hover and the
completion list where they show, the context menu, and the options of the view (wrapping, whitespace, zoom) and that
they are remembered.
"""

from pathlib import Path

from PyQt6.QtCore import QObject, QPointF, QRectF, QSettings, Qt
from PyQt6.QtGui import QTextOption

from openhasp_config_manager.gui.domain.variables.usages import Usage
from openhasp_config_manager.gui.quick.code.backend import MODE_KEY, ORIENTATION_KEY, WHITESPACE_KEY, WRAP_KEY
from tests.helpers import DEVICE_DIR


def _open(ui, path: Path, line: int = 1, mode: str = "source"):
    ui.app.code.setMode(mode)
    assert ui.app.code.open_file(path, line)
    ui.settle()
    return ui.app.code.editor_of(path)


def _write(cfg_root: Path, name: str, text: str) -> Path:
    path = cfg_root / DEVICE_DIR / name
    path.write_text(text)
    return path


def _scene_rect(ui, editor, position: int) -> QRectF:
    """:return: the rectangle of the cursor at a position of the file (no folds), in the window"""
    rect = editor.view.rectangle(position)
    return ui.item("textEdit").mapRectToScene(rect)


def _popup(ui, name: str):
    """A popup of the editor (a QObject child of an item, made by a `Loader`)."""
    for item in ui.all_items():
        found = item.findChild(QObject, name, Qt.FindChildOption.FindDirectChildrenOnly)
        if found is not None:
            return found
    raise AssertionError(f"no popup named {name!r}")


def _hover(ui, editor, position: int):
    """The mouse rests on a position of the file: :return: the card and the rectangle of the line there, in the window"""
    rect = editor.view.rectangle(position)
    editor.mouseMoved(rect.left() + 2, rect.center().y(), False)
    ui.wait_until(lambda: ui.shows("hoverCard"), 1000)
    ui.settle()
    card = ui.item("hoverCard")
    return card.mapRectToScene(QRectF(0, 0, card.width(), card.height())), _scene_rect(ui, editor, position)


class TestPainted:
    def test_swatches_are_painted_in_the_gutter(self, ui, cfg_root):
        path = _write(cfg_root, "colors.jsonl", '{"bg_color": "#FF0000"}\n')
        _open(ui, path)
        swatch = ui.item("gutterSwatch_1")

        image = ui.grab()

        area = swatch.mapRectToScene(QRectF(0, 0, swatch.width(), swatch.height())).toRect()
        assert area.width() > 0
        assert any(
            image.pixelColor(x, y).red() > 200 and image.pixelColor(x, y).green() < 60 and image.pixelColor(x, y).blue() < 60
            for x in range(area.left(), area.right() + 1)
            for y in range(area.top(), area.bottom() + 1)
        )

    def test_the_line_of_the_cursor_does_not_hide_the_color_of_a_color_string(self, ui, cfg_root):
        # GIVEN: a color string in the line of the cursor: it is shown on its color (white), with dark text
        path = _write(cfg_root, "colors.yaml", 'c: "#ffffff"\n')
        editor = _open(ui, path, 1)
        assert editor.cursor_line_column[0] == 1
        assert ui.items("mark_line")

        # WHEN
        image = ui.grab()

        # THEN: the string still has its light background, not the dark one of the editor
        rect = _scene_rect(ui, editor, len('c: "#fff'))
        assert image.pixelColor(round(rect.left()), round(rect.top()) + 1).lightness() > 150


class TestHoverCardPlace:
    def test_above_the_property_if_there_is_room(self, ui, page):
        editor = _open(ui, page, 2)
        card, line = _hover(ui, editor, editor.position_of(2, 3))
        assert card.bottom() <= line.top()

    def test_below_if_there_is_no_room_above_and_never_on_the_property(self, ui, page):
        # GIVEN: the Code view at the top right of the window, its first line close to the top
        ui.app.toolWindows.move("jsonl_dock", "right_top", 0)
        editor = _open(ui, page, 1)

        # WHEN
        card, line = _hover(ui, editor, editor.position_of(1, 3))

        # THEN
        assert card.top() >= line.bottom()
        assert not card.intersects(line)
        assert QRectF(0, 0, ui.window.width(), ui.window.height()).contains(card)

    def test_the_card_and_the_list_show_after_the_view_was_closed_and_opened_again(self, ui, page):
        # GIVEN: the view made again (its overlays were made before it had a window again)
        ui.app.toolWindows.close("jsonl_dock")
        ui.settle()
        ui.app.toolWindows.open("jsonl_dock")
        editor = _open(ui, page, 2)

        # THEN: the card of the hover
        _hover(ui, editor, editor.position_of(2, 3))
        assert ui.text("helpName") == "page"

        # and the completion list
        editor.hide_hover()
        ui.focus("textEdit")
        editor.go_to(4, 0)
        ui.type('{"bg_c')
        ui.wait_until(lambda: ui.shows("completionList"))
        ui.key(Qt.Key.Key_Escape)

        # and the usages of a variable
        ui.app.code.usages_of = lambda path, name: [Usage(page, 1, 1, 4), Usage(page, 3, 1, 4)]
        ui.app.code._show_usages(page, "x", 10, 10)
        ui.settle()
        assert ui.shows("usagesPopover")
        ui.key(Qt.Key.Key_Escape)


class TestCompletionHelp:
    def test_the_explanation_shows_beside_the_list_only_if_there_is_room(self, ui, page):
        editor = _open(ui, page, 4)
        ui.focus("textEdit")
        ui.type('{"obj": "slider", "va')
        ui.wait_until(lambda: ui.shows("completionList"))
        assert editor.completion["help"]["shown"]
        ui.wait_until(lambda: ui.shows("completionHelp"))
        listed, help = ui.item("completionList"), ui.item("completionHelp")
        list_rect = listed.mapRectToScene(QRectF(0, 0, listed.width(), listed.height()))
        help_rect = help.mapRectToScene(QRectF(0, 0, help.width(), help.height()))
        assert help_rect.left() >= list_rect.right() or help_rect.right() <= list_rect.left()

        # WHEN: the window is too narrow for it beside the list
        ui.window.setWidth(round(list_rect.width() + help.width() / 2))
        ui.settle()

        # THEN: only the list
        assert ui.shows("completionList") and not ui.shows("completionHelp")


class TestContextMenu:
    def test_the_actions_of_the_text(self, ui, page):
        editor = _open(ui, page, 1)
        edit = ui.item("textEdit")
        rect = editor.view.rectangle(3)

        ui.click(edit, button=Qt.MouseButton.RightButton, at=QPointF(rect.left() + 2, rect.center().y()))

        menu = _popup(ui, "editorMenu")
        ui.wait_until(lambda: menu.property("opened"))
        texts = [str(item.property("text")) for item in ui.all_items() if item.isVisible() and item.property("text")]
        assert any(text.startswith("Format document") for text in texts)
        assert any(text.startswith("Fold all") for text in texts)
        assert any(text.startswith("Rename id") for text in texts)
        ui.key(Qt.Key.Key_Escape)
        ui.wait_until(lambda: not menu.property("visible"))


class TestOptions:
    def test_wrapping_and_whitespace_apply_to_open_and_new_tabs(self, ui, cfg_root):
        # GIVEN: two files with a line longer than the view, one of them open
        long = '{"page": 1, "id": 1, "text": "' + "x" * 300 + '"}\n'
        first, second = _write(cfg_root, "first.jsonl", long), _write(cfg_root, "second.jsonl", long)
        code = ui.app.code
        edit = _open(ui, first).view.edit
        assert edit.property("contentWidth") > edit.width()

        # WHEN
        code.setWordWrap(True)
        code.setShowWhitespace(True)
        _open(ui, second)

        # THEN: both wrap their lines and show the whitespace
        for path in (first, second):
            editor = code.editor_of(path)
            assert editor.view.edit.property("contentWidth") <= editor.view.edit.width()
            assert editor.view.document.defaultTextOption().flags() & QTextOption.Flag.ShowTabsAndSpaces

        code.setShowWhitespace(False)
        assert not code.editor_of(first).view.document.defaultTextOption().flags() & QTextOption.Flag.ShowTabsAndSpaces

    def test_zoom_and_its_reset(self, ui, page):
        _open(ui, page)
        edit = ui.item("textEdit")
        size = edit.property("font").pointSize()

        ui.app.code.zoom(2)
        ui.settle()
        assert edit.property("font").pointSize() == size + 2

        ui.app.code.resetZoom()
        ui.settle()
        assert edit.property("font").pointSize() == 10

    def test_the_gutter_has_room_for_the_line_numbers(self, ui, page):
        editor = _open(ui, page)
        editor.set_text('{"a": 1}\n' * 200)
        ui.settle()
        assert ui.item("gutter").width() > 20

    def test_mode_and_layout_are_remembered(self, make_window, page):
        from openhasp_config_manager.gui.quick.app import close_window

        # GIVEN
        ui = make_window()
        code = ui.app.code
        code.setMode("split")
        code.toggleOrientation()
        code.setWordWrap(True)
        code.setShowWhitespace(True)
        settings = QSettings()
        assert (settings.value(MODE_KEY), settings.value(ORIENTATION_KEY)) == ("split", "vertical")
        assert settings.value(WRAP_KEY, type=bool) and settings.value(WHITESPACE_KEY, type=bool)

        # WHEN: a window of the next start
        close_window(ui.engine, ui.app)
        again = make_window().app.code

        # THEN
        assert again.mode == "split" and again.vertical and again.wordWrap and again.showWhitespace
        again.toggleOrientation()
        assert not again.vertical

    def test_an_unknown_stored_mode_falls_back_to_rendered(self, make_window):
        QSettings().setValue(MODE_KEY, "nonsense")
        assert make_window().app.code.mode == "rendered"

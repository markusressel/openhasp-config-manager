"""
The Code view in the Qt Quick window: tabs of files, save, closing, changes on disk, the find bar, Source / Split /
Rendered, and what connects it with the draft (`CodeSync`). The widget window's tests of the same behavior are
`tests/gui/source_editor_test.py` and `tests/gui/source_editor_window_test.py`.
"""

import os
from pathlib import Path

from PyQt6.QtCore import QPoint, QPointF, QSettings, Qt

from openhasp_config_manager.gui.domain.tokens import ThemeMode
from openhasp_config_manager.gui.quick.code.backend import MODE_KEY, SPLIT_KEY
from openhasp_config_manager.gui.quick.window.dialogs import DISCARD
from tests.gui.quick.code.conftest import PAGE
from tests.gui.quick.shared.helpers import find_object
from tests.helpers import DEVICE_DIR

SHOTS = os.environ.get("OHCM_SHOTS")
CTRL = Qt.KeyboardModifier.ControlModifier
SHIFT = Qt.KeyboardModifier.ShiftModifier


def _shot(ui, name: str):
    if SHOTS:
        ui.grab(Path(SHOTS) / f"code_{name}.png")


def _open(ui, path: Path, line: int = 1, mode: str = "source"):
    ui.app.code.setMode(mode)
    assert ui.app.code.open_file(path, line)
    ui.settle()
    return ui.app.code.editor_of(path)


def _type(ui, text: str):
    ui.focus("textEdit")
    ui.type(text)


class TestTabs:
    def test_a_file_opens_in_a_tab_at_its_line(self, ui, page):
        editor = _open(ui, page, 2)

        assert ui.shows("fileTab_editor.jsonl")
        assert ui.item("textEdit").property("text") == PAGE
        assert editor.cursor_line_column == (2, 1)
        assert ui.text("codeStatus").startswith("Ln 2, Col 1")
        _shot(ui, "tab")

    def test_a_second_file_gets_a_tab_and_switching_keeps_both(self, ui, page, cfg_root):
        other = cfg_root / DEVICE_DIR / "boot.cmd"
        _open(ui, page)
        _open(ui, other)

        assert ui.app.code.open_files() == [page, other]
        ui.click("fileTab_editor.jsonl")
        assert ui.app.code.current_file == page
        # both editors are made and kept, one shows
        assert len([item for item in ui.all_items() if item.objectName() == "textEdit"]) == 2
        assert len(ui.items("textEdit")) == 1

    def test_nothing_open_shows_the_placeholder(self, ui):
        ui.app.code.setMode("source")
        ui.settle()
        assert ui.shows("codePlaceholder")

    def test_a_file_that_cannot_be_read_is_reported(self, ui, cfg_root):
        failed = []
        ui.app.status.failed.connect(lambda what, why: failed.append(what))
        folder = cfg_root / DEVICE_DIR
        assert not ui.app.code.open_file(folder)
        assert failed


class TestSaveAndClose:
    def test_typing_marks_the_tab_and_ctrl_s_saves_it(self, ui, page):
        _open(ui, page, 1)
        _type(ui, "x")
        assert ui.shows("fileTabDirty_editor.jsonl")

        ui.key(Qt.Key.Key_S, CTRL)

        assert page.read_text().startswith("x")
        assert ui.app.code.dirty_files() == []
        ui.wait_until(lambda: not ui.shows("fileTabDirty_editor.jsonl"))

    def test_saving_a_file_updates_the_pages(self, ui, page):
        editor = _open(ui, page, 2)
        editor.replace_text(PAGE.replace('"Hello"', '"Bye"'))

        assert ui.app.code.save(page)

        ui.wait_until(lambda: find_object(ui.app.tabs.session, 1)["text"] == "Bye")

    def test_overwriting_a_file_changed_on_disk_asks(self, ui, page, dialogs):
        editor = _open(ui, page)
        editor.replace_text("mine")
        page.write_text("theirs")
        ui.app.code.external_changes({page.resolve()})

        assert ui.app.code.banner["shown"]
        assert not ui.app.code.save(page)
        assert dialogs.titles[-1] == "Overwrite file?"
        assert page.read_text() == "theirs"

    def test_closing_a_changed_tab_asks(self, ui, page, dialogs):
        editor = _open(ui, page)
        editor.replace_text("changed")
        ui.app.code.close(str(page))
        assert ui.app.code.open_files() == [page]  # cancelled

        dialogs.answer = DISCARD
        ui.app.code.close(str(page))
        assert ui.app.code.open_files() == []
        assert page.read_text() == PAGE

    def test_the_close_button_of_the_tab(self, ui, page):
        _open(ui, page)
        ui.click("fileTabClose_editor.jsonl")
        assert ui.app.code.open_files() == []


class TestChangesOnDisk:
    def test_a_tab_without_changes_follows_the_file(self, ui, page):
        _open(ui, page)
        page.write_text('{"page": 1, "id": 0}\n')
        ui.app.code.external_changes({page.resolve()})
        ui.settle()
        assert ui.item("textEdit").property("text") == '{"page": 1, "id": 0}\n'

    def test_a_tab_with_changes_shows_a_banner_and_reload_drops_them(self, ui, page):
        editor = _open(ui, page)
        editor.replace_text("mine")
        page.write_text("theirs")
        ui.app.code.external_changes({page.resolve()})
        ui.settle()
        assert ui.shows("diskBanner")
        _shot(ui, "banner")

        ui.click("reloadFromDisk")

        assert editor.text == "theirs"
        ui.wait_until(lambda: not ui.app.code.banner["shown"])

    def test_keep_my_version_keeps_the_changes(self, ui, page):
        editor = _open(ui, page)
        editor.replace_text("mine")
        page.write_text("theirs")
        ui.app.code.external_changes({page.resolve()})
        ui.settle()

        ui.click("keepMine")

        assert editor.text == "mine"
        assert not ui.app.code.banner["shown"]


class TestFindBar:
    def test_ctrl_f_opens_the_bar_with_the_focus_and_enter_finds(self, ui, page):
        editor = _open(ui, page, 1)
        ui.focus("textEdit")
        ui.key(Qt.Key.Key_F, CTRL)
        ui.wait_until(lambda: ui.item("findField").property("activeFocus"))

        ui.type("page")
        assert "3" in ui.app.code.find["status"]
        ui.key(Qt.Key.Key_Return)
        first = editor.selection
        ui.key(Qt.Key.Key_Return)
        assert editor.selection != first
        assert editor.selected_text() == "page"
        _shot(ui, "find")

        ui.key(Qt.Key.Key_Escape)
        assert not ui.app.code.find["open"]
        ui.wait_until(lambda: ui.item("textEdit").property("activeFocus"))

    def test_replace_all(self, ui, page):
        editor = _open(ui, page)
        ui.app.code.openFind()
        ui.app.code.setFind('"page": 1', False, False, False)
        ui.app.code.replaceAll('"page": 2')
        assert editor.text == PAGE.replace('"page": 1', '"page": 2')

    def test_an_invalid_regex_says_so(self, ui, page):
        _open(ui, page)
        ui.app.code.openFind()
        ui.app.code.setFind("(", False, False, True)
        assert ui.app.code.find["invalid"]


class TestModes:
    def test_the_modes_build_what_they_show_and_are_remembered(self, ui, page):
        code = ui.app.code
        code.setMode("rendered")
        ui.settle()
        assert ui.shows("renderedPane") and ui.find("sourcePane") is None

        code.setMode("split")
        ui.settle()
        assert ui.shows("renderedPane") and ui.shows("sourcePane")
        assert QSettings().value(MODE_KEY) == "split"
        # side by side, half each
        source, rendered = ui.item("sourceLoader"), ui.item("renderedLoader")
        assert 0 < source.width() < rendered.x() and abs(source.width() - rendered.width()) <= 1

        # the handle between them moves the border, and its place is remembered
        handle = ui.item("codeSplitHandle")
        start = ui.center(handle)
        ui.drag(start, QPoint(start.x() - round(source.width() / 2), start.y()))
        assert source.width() < rendered.width() / 2
        assert 0.1 <= code.split < 0.4 and QSettings().value(SPLIT_KEY, type=float) == code.split

        code.toggleOrientation()
        ui.settle()
        assert code.vertical

    def test_the_rendered_view_shows_the_objects_of_the_open_file_and_marks_the_selected_one(self, ui, page):
        _open(ui, page, mode="split")
        text = ui.item("renderedText").property("text")
        assert text.count("\n") == 2 and '"text":"Hello"' in text

        ui.app.tabs.editor.set_edit_mode(True)
        ui.app.tabs.editor.select([find_object(ui.app.tabs.session, 1)])
        ui.settle()
        assert len(ui.items("renderedSelected")) == 1
        _shot(ui, "split")

    def test_the_rendered_view_scrolls_to_the_selected_object(self, make_window, page):
        # GIVEN: more objects than the rendered view shows
        page.write_text('{"page": 1, "id": 0}\n' + "".join(f'{{"page": 1, "id": {i}, "obj": "btn"}}\n' for i in range(1, 80)))
        ui = make_window()
        _open(ui, page, mode="split")
        flick = ui.item("renderedFlick")
        assert flick.property("contentHeight") > 2 * flick.height() and flick.property("contentY") == 0

        # WHEN: the last one is selected
        ui.app.tabs.editor.set_edit_mode(True)
        ui.app.tabs.editor.select([find_object(ui.app.tabs.session, 79)])
        ui.settle()

        # THEN: its line shows
        line = ui.items("renderedSelected")[0]
        assert flick.property("contentY") <= line.y() and line.y() + line.height() <= flick.property("contentY") + flick.height()

    def test_the_rendered_view_says_when_it_is_out_of_date(self, ui, page):
        editor = _open(ui, page, mode="split")
        editor.replace_text(PAGE + "\n")
        ui.settle()
        assert ui.app.code.rendered["outOfDate"]
        assert ui.shows("renderedOutOfDate")


class TestSync:
    def test_the_views_follow_only_the_draft_the_page_editor_shows(self, ui, page):
        _open(ui, page, mode="split")
        assert '"text":"Hello"' in ui.app.code.rendered["text"]

        # WHEN: the tab has another draft than its page editor shows (the device is loaded again)
        tab = ui.app.tabs.active
        drafts = ui.app.tabs.drafts.sessions
        shown = drafts[tab.session_key]
        drafts[tab.session_key] = object()
        try:
            ui.app.code.sync.update_file_view()
            # THEN: the rendered view doesn't show the objects of the old one
            assert ui.app.code.rendered["text"] == ""
        finally:
            drafts[tab.session_key] = shown
        ui.app.code.sync.update_file_view()
        assert '"text":"Hello"' in ui.app.code.rendered["text"]

    def test_selecting_an_object_shows_its_line(self, ui, page):
        ui.app.code.setMode("source")
        ui.app.tabs.editor.set_edit_mode(True)
        ui.app.tabs.editor.select([find_object(ui.app.tabs.session, 2)])
        ui.settle()
        editor = ui.app.code.editor_of(page)
        assert editor is not None and editor.cursor_line_column[0] == 3
        assert editor.flashed_lines == (3, 3)

    def test_the_object_of_the_cursor_is_selected_in_the_preview(self, ui, page):
        ui.app.tabs.editor.set_edit_mode(True)
        _open(ui, page, 1)
        ui.focus("textEdit")
        ui.key(Qt.Key.Key_Down)
        ui.key(Qt.Key.Key_Down)
        ui.settle()
        assert [obj["id"] for obj in ui.app.tabs.editor.selected] == [2]

    def test_problems_of_the_page_are_marked_in_the_source(self, ui, page, cfg_root):
        page.write_text(PAGE + '{"page": 1, "id": 2, "obj": "label"}\n')
        ui.app.config.changedOnDisk.emit({page.resolve()})
        ui.wait_until(lambda: ui.app.tabs.editor.problems)
        editor = _open(ui, page)
        ui.wait_until(lambda: editor.app_markers)
        assert any(row["severity"] for row in editor.gutter)
        _shot(ui, "problem")

    def test_open_files_are_remembered_and_the_state_describes_them(self, ui, page):
        _open(ui, page, 2)
        session = ui.app.ui_session.session
        assert session.open_files == [f"{DEVICE_DIR}/editor.jsonl"]
        state = ui.app.code.state()
        assert state["mode"] == "source"
        assert state["current"] == f"{DEVICE_DIR}/editor.jsonl"
        assert state["files"] == [
            {"file": f"{DEVICE_DIR}/editor.jsonl", "dirty": False, "conflict": False, "line": 2, "column": 1}
        ]


class TestEditMenu:
    def test_undo_of_the_edit_menu_is_the_editors_own_while_it_has_the_focus(self, ui, page):
        editor = _open(ui, page, 1)
        _type(ui, "x")
        assert "undo" in ui.app.code.editable

        ui.app.code.edit("undo")

        assert editor.text == PAGE


class TestThemes:
    def test_light(self, make_window, page):
        ui = make_window(mode=ThemeMode.LIGHT)
        editor = _open(ui, page, 2)
        editor.set_app_markers([])
        _shot(ui, "light")
        assert editor.dark is False



class TestOverlays:
    """The completion list, the card of the hover and the usages are items of the window, next to the text."""

    def test_the_completion_list_follows_typing_and_enter_chooses(self, ui, page):
        editor = _open(ui, page, 4)
        _type(ui, '{"bg_c')
        ui.wait_until(lambda: ui.shows("completionList"))
        assert ui.shows("completion_bg_color")
        _shot(ui, "completion")

        ui.key(Qt.Key.Key_Return)

        assert not ui.shows("completionList")
        assert editor.text.split("\n")[3] == '{"bg_color": ""}'

    def test_the_completion_list_follows_a_backspace_and_closes_without_a_prefix(self, ui, page):
        editor = _open(ui, page, 4)
        _type(ui, '{"bg_c')
        ui.wait_until(lambda: ui.shows("completionList"))
        assert editor.completion["words"] == ["bg_color"]

        ui.key(Qt.Key.Key_Backspace)
        ui.settle()
        assert editor.completion["shown"] and len(editor.completion["words"]) > 1

        for _ in range(3):
            ui.key(Qt.Key.Key_Backspace)
        ui.settle()
        assert not editor.completion["shown"]

    def test_shift_tab_with_the_list_open_does_not_indent(self, ui, page):
        editor = _open(ui, page, 4)
        _type(ui, '{"bg_c')
        ui.wait_until(lambda: ui.shows("completionList"))
        line = editor.text.split("\n")[3]

        ui.key(Qt.Key.Key_Backtab, Qt.KeyboardModifier.ShiftModifier)
        ui.settle()

        assert editor.text.split("\n")[3] == line
        assert not editor.completion["shown"]

    def test_dragging_the_selection_moves_it(self, ui, page):
        editor = _open(ui, page, 1)
        first = editor.text.split("\n")[0]
        assert first == '{"page": 1, "id": 0}'
        editor.set_selection(2, 6)
        ui.settle()
        edit = ui.item("textEdit")

        def point(position: int, dx: float):
            rect = editor.view.rectangle(position)
            return edit.mapToScene(QPointF(rect.left() + dx, rect.center().y())).toPoint()

        # WHEN: the selection is dragged to the end of the line
        ui.drag(point(3, 2), point(len(first), 2))

        # THEN: it moved there, selected, as one step of the undo
        assert editor.text.split("\n")[0] == '{"": 1, "id": 0}page'
        assert editor.selected_text() == "page"
        editor.undo()
        assert editor.text.split("\n")[0] == first

        # a click on the selection without dragging places the cursor
        editor.set_selection(2, 6)
        ui.settle()
        ui.click(edit, at=edit.mapFromScene(QPointF(point(4, 0))))
        assert editor.selection == (4, 4)

    def test_dragging_the_selection_out_of_the_text_moves_nothing(self, ui, page):
        editor = _open(ui, page, 1)
        editor.set_selection(2, 6)
        ui.settle()
        edit = ui.item("textEdit")
        rect = editor.view.rectangle(3)
        start = edit.mapToScene(QPointF(rect.left() + 2, rect.center().y())).toPoint()

        # WHEN: it is dropped on the left edge of the window (another view), and below the text (the bar of the window)
        ui.drag(start, QPoint(2, start.y()))
        ui.drag(start, QPoint(start.x(), ui.window.height() - 2))

        # THEN: the text stays as it was
        assert editor.text == PAGE

    def test_the_card_of_the_hover_shows_above_the_property(self, ui, page):
        from PyQt6.QtCore import QPointF
        from PyQt6.QtTest import QTest

        editor = _open(ui, page, 2)
        edit = ui.item("textEdit")
        rect = editor.view.rectangle(editor.position_of(2, 3))
        point = edit.mapToScene(QPointF(rect.left() + 2, rect.center().y())).toPoint()
        ui.grab()
        QTest.mouseMove(ui.window, point)
        ui.wait_until(lambda: ui.shows("hoverCard"), 1000)

        card = ui.item("hoverCard")
        assert card.mapToScene(QPointF(0, card.height())).y() <= point.y()
        assert ui.text("helpName") == "page"
        _shot(ui, "hover")

        # its text can be selected (to copy it)
        summary = ui.item("helpSummary")
        top_left = summary.mapToScene(QPointF(2, 4)).toPoint()
        ui.drag(top_left, top_left + QPoint(round(summary.width() / 2), 0))
        assert ui.shows("hoverCard") and summary.property("selectedText")

    def test_several_usages_are_listed_to_choose_from(self, ui, page, cfg_root):
        from openhasp_config_manager.gui.domain.variables.usages import Usage

        _open(ui, page, 2)
        ui.app.code.usages_of = lambda path, name: [Usage(page, 1, 1, 4), Usage(page, 3, 1, 4)]
        ui.app.code._show_usages(page, "x", 10, 10)
        ui.settle()
        # a ListView makes its rows when the window lays it out
        ui.grab()
        _shot(ui, "usages")
        assert ui.shows("usagesPopover") and len(ui.items("usage_1")) == 1

        ui.key(Qt.Key.Key_Down)
        ui.key(Qt.Key.Key_Return)

        assert not ui.app.code.usages["shown"]
        assert ui.app.code.current_editor.cursor_line_column[0] == 3

        # Esc closes the card, and the text has the focus again
        ui.app.code._show_usages(page, "x", 10, 10)
        ui.settle()
        assert ui.item("usagesList").hasActiveFocus()
        ui.key(Qt.Key.Key_Escape)
        assert not ui.app.code.usages["shown"]
        ui.wait_until(lambda: ui.item("textEdit").hasActiveFocus())

    def test_usages_are_grouped_by_file_and_the_keys_skip_the_files(self, ui, page, cfg_root):
        from openhasp_config_manager.gui.domain.variables.usages import Usage

        _open(ui, page, 2)
        other = page.parent / "other.jsonl"
        ui.app.code.usages_of = lambda path, name: [Usage(page, 1, 1, 4), Usage(other, 2, 1, 4), Usage(page, 3, 1, 4)]
        ui.app.code._show_usages(page, "x", 10, 10)
        ui.settle()
        ui.grab()

        rows = ui.app.code.usages["items"]
        assert [row["header"] for row in rows] == [True, False, False, True, False]
        assert rows[0]["text"].endswith("(2)") and rows[3]["text"].endswith("other.jsonl  (1)")
        # the code of a usage and its preview are in the colors of the syntax, the lines numbered from `firstLine`
        assert "<span" in rows[1]["code"] and rows[1]["firstLine"] == 1
        assert len(ui.items("usageFile_0")) == 1 and len(ui.items("usageFile_3")) == 1

        ui.key(Qt.Key.Key_Down)
        ui.key(Qt.Key.Key_Down)
        assert ui.item("usagesList").property("currentIndex") == 4
        ui.key(Qt.Key.Key_Up)
        ui.key(Qt.Key.Key_Return)
        assert ui.app.code.current_editor.cursor_line_column[0] == 3


class TestFileOperations:
    def test_a_moved_file_keeps_its_tab_and_a_deleted_one_closes(self, ui, page, cfg_root):
        from openhasp_config_manager.gui.domain.file_operations import FilePlan

        _open(ui, page)
        target = cfg_root / DEVICE_DIR / "moved.jsonl"
        page.rename(target)

        ui.app.code.follow(FilePlan("Rename", moves=[(page, target)]))

        assert ui.app.code.open_files() == [target.resolve()]
        target.unlink()
        ui.app.code.follow(FilePlan("Delete", deletes=[target]))
        assert ui.app.code.open_files() == []


class TestFoldingInTheWindow:
    def test_a_click_on_the_marker_folds_the_object(self, ui, cfg_root):
        path = cfg_root / DEVICE_DIR / "multi.jsonl"
        path.write_text('{\n  "page": 1,\n  "id": 5,\n  "obj": "btn"\n}\n{"page": 1, "id": 6}\n')
        editor = _open(ui, path, 6)

        ui.click("foldMarker_1")

        assert editor.is_folded(1)
        assert ui.item("textEdit").property("text").startswith("{ … }\n")
        _shot(ui, "folded")
        ui.click("foldMarker_1")
        assert not editor.is_folded(1)

        # the number of the line folds it too: the whole row of the gutter
        row = ui.item("gutterLine_1")
        ui.click(row, at=QPointF(row.width() / 2, row.height() / 2))
        assert editor.is_folded(1)

    def test_a_click_on_the_placeholder_unfolds_it(self, ui, cfg_root):
        path = cfg_root / DEVICE_DIR / "multi.jsonl"
        path.write_text('{\n  "page": 1,\n  "id": 5,\n  "obj": "btn"\n}\n{"page": 1, "id": 6}\n')
        editor = _open(ui, path, 6)
        ui.click("foldMarker_1")
        assert editor.is_folded(1)

        # a click on the "…"
        middle = editor.view.rectangle(3)
        ui.click("textEdit", at=QPointF(middle.left(), middle.center().y()))

        assert not editor.is_folded(1)
        assert ui.item("textEdit").property("text").startswith('{\n  "page": 1,')
        assert editor.cursor_line_column == (1, 2)


class TestPreviewTabsAndJumps:
    """Ports of `test_preview_tab_is_replaced_by_the_next_one`, `test_edited_or_opened_for_real_tabs_stay` and
    `test_back_and_forward_buttons_follow_the_jumps` of the widget window."""

    def test_a_preview_tab_is_replaced_by_the_next_one_unless_edited_or_opened_for_real(self, ui, cfg_root):
        folder = cfg_root / DEVICE_DIR
        for name in ("a.jsonl", "b.jsonl", "c.jsonl"):
            (folder / name).write_text('{"page": 1, "id": 0}\n')
        code = ui.app.code
        code.setMode("source")

        code.open_file(folder / "a.jsonl", preview=True)
        code.open_file(folder / "b.jsonl", preview=True)
        assert [path.name for path in code.open_files()] == ["b.jsonl"]

        _type(ui, " ")
        code.open_file(folder / "c.jsonl", preview=True)
        code.open_file(folder / "a.jsonl", preview=True)
        code.open_file(folder / "a.jsonl")
        code.open_file(folder / "c.jsonl", preview=True)
        assert [path.name for path in code.open_files()] == ["b.jsonl", "a.jsonl", "c.jsonl"]

    def test_the_back_and_forward_buttons_of_the_mouse_follow_the_jumps(self, ui, page, cfg_root):
        # GIVEN: a jump from boot.cmd to a line of the page
        boot = cfg_root / DEVICE_DIR / "boot.cmd"
        _open(ui, boot, 2)
        ui.app.code.open_file(page, 3)
        ui.settle()
        assert ui.app.code.current_file == page

        # WHEN: back
        ui.click(_shown_text(ui), button=Qt.MouseButton.BackButton)

        # THEN: the place the jump came from
        assert ui.app.code.current_file == boot.resolve()
        assert ui.app.code.location.line == 2

        # WHEN: forward, over the bar of the view (anywhere over the view)
        ui.click(ui.item("codeMode"), button=Qt.MouseButton.ForwardButton)

        # THEN
        assert ui.app.code.current_file == page
        assert ui.app.code.location.line == 3


def _shown_text(ui):
    """The text of the tab that shows (each open tab has one)."""
    return next(item for item in ui.items("textEdit") if item.isVisible())


class TestSaveWithADraft:
    def test_saving_with_a_changed_draft_offers_the_reload_banner(self, ui, page):
        """The port of the widget window's test of the same name (`tests/gui/source_editor_window_test.py`)."""
        # GIVEN: the draft has a change, and the text of its file another one
        session = ui.app.tabs.session
        session.set_source_value(find_object(session, 1), "x", 20)
        editor = _open(ui, page)
        editor.replace_text(PAGE.replace('"x": 10', '"x": 55'))

        # WHEN: Ctrl+S in the text
        ui.focus("textEdit")
        ui.key(Qt.Key.Key_S, CTRL)

        # THEN: the file is written, the draft keeps its change and offers to reload
        assert '"x": 55' in page.read_text()
        assert ui.app.tabs.diskChanges.shown
        assert find_object(ui.app.tabs.session, 1)["x"] == 20


class TestProblems:
    def test_the_problems_are_looked_for_once_the_text_shows(self, make_window, cfg_root):
        """Not while it loads: in a thread, the check would hold up every call of QML into Python (a third of the load)."""
        from openhasp_config_manager.gui.quick.shared.config import at_once

        checks = []

        def background(work, on_success, on_error):
            checks.append(work)
            at_once(work, on_success, on_error)

        ui = make_window(background=background)
        path = cfg_root / DEVICE_DIR / "broken.jsonl"
        path.write_text('{"page": 1, "id": 1,\n')
        checks.clear()

        editor = _open(ui, path)
        assert checks == [] and editor.issues == []

        ui.grab()
        ui.wait_until(lambda: editor.issues != [])
        assert len(checks) == 1


    def test_nothing_of_an_editor_runs_after_its_tab_closed_or_the_window(self, ui, page, cfg_root):
        editor = _open(ui, page)
        _type(ui, "x")
        assert editor._issue_timer.isActive()

        ui.app.code.shutdown()

        assert not editor._issue_timer.isActive()

        other = cfg_root / DEVICE_DIR / "boot.cmd"
        second = _open(ui, other)
        _type(ui, "y")
        assert second._issue_timer.isActive()
        ui.app.code.close_tab(other, ask=False)
        assert not second._issue_timer.isActive()


class TestScrolling:
    def test_no_scroll_bar_while_the_text_fits(self, ui, page):
        # GIVEN: a narrow source pane (it scrolls sideways), and a text a little lower than it
        editor = _open(ui, page, mode="split")
        ui.app.code.setSplit(0.1)
        ui.settle()
        flick, edit = ui.item("editorFlick"), ui.item("textEdit")
        line = edit.property("contentHeight") / (PAGE.count("\n") + 1)
        lines = int((flick.height() - bottom_bar(flick)) // line)
        editor.set_text("".join(f'{{"page": 1, "id": {i}, "text": "a long line, longer than the pane"}}\n' for i in range(lines - 1)))
        ui.settle()
        assert edit.property("contentHeight") + bottom_bar(flick) <= flick.height()

        # THEN: it doesn't scroll up and down
        assert bar(flick, Qt.Orientation.Vertical).property("size") == 1.0
        assert bar(flick, Qt.Orientation.Horizontal).property("size") < 1.0

        # WHEN: a line more than fits
        editor.set_text(editor.text + "\n" * 3)
        ui.settle()

        # THEN: it does, and the last line can be scrolled above the bar at the bottom
        assert bar(flick, Qt.Orientation.Vertical).property("size") < 1.0
        assert flick.property("contentHeight") >= edit.property("contentHeight") + bottom_bar(flick)


def bar(flick, orientation):
    """The scroll bar of a Flickable in an orientation."""
    from PyQt6.QtQuick import QQuickItem

    return next(
        item
        for item in flick.findChildren(QQuickItem)
        if item.metaObject().className().startswith("ScrollBar") and item.property("orientation") == orientation
    )


def bottom_bar(flick) -> float:
    """The height of the scroll bar at the bottom."""
    return bar(flick, Qt.Orientation.Horizontal).height()

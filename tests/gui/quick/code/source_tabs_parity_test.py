"""
The tabs of the Code view (`CodeBackend`) in the Qt Quick window: what the widget window's `SourceEditorWidget` tests
(`tests/gui/source_editor_test.py`) check and `code_view_test.py` doesn't yet: opening, saving and closing details,
changes on disk, markers, the status line, the find bar, renaming ids and following references.
"""

from pathlib import Path

import pytest
from PyQt6.QtCore import Qt

from openhasp_config_manager.gui.domain.problems import Severity
from openhasp_config_manager.gui.domain.source.buffers import DiskChange
from openhasp_config_manager.gui.domain.source.issues import SourceIssue
from openhasp_config_manager.gui.quick.window.dialogs import CANCEL, DISCARD, SAVE
from tests.helpers import DEVICE_DIR

A = '{"page": 1, "id": 1}\n{"page": 1, "id": 2}\n'
B = '{"page": 2, "id": 1}\n'


@pytest.fixture
def folder(cfg_root) -> Path:
    """The folder of the test device, with two files of objects and one of variables."""
    folder = (cfg_root / DEVICE_DIR).resolve()
    (folder / "a.jsonl").write_text(A)
    (folder / "b.jsonl").write_text(B)
    (folder / "vars.yaml").write_text("a: 1\n")
    return folder


def _open(ui, path: Path, line=None, column: int = 0):
    ui.app.code.setMode("source")
    assert ui.app.code.open_file(path, line, column)
    ui.settle()
    return ui.app.code.editor_of(path)


class TestOpen:
    def test_nothing_is_open_at_first(self, ui):
        code = ui.app.code
        assert code.open_files() == []
        assert code.current_file is None and code.current_editor is None
        assert not code.save()

    def test_a_file_opened_again_keeps_its_tab(self, ui, folder):
        _open(ui, folder / "a.jsonl", line=2)
        _open(ui, folder / "vars.yaml")
        _open(ui, folder / "a.jsonl")
        code = ui.app.code
        assert [path.name for path in code.open_files()] == ["a.jsonl", "vars.yaml"]
        assert code.current_file == folder / "a.jsonl"
        assert code.current_editor.cursor_line_column[0] == 2
        assert code.editor_of(folder / "vars.yaml").language.value == "yaml"
        assert code.editor_of(folder / "nope") is None

    def test_a_file_that_cannot_be_decoded(self, ui, folder):
        (folder / "bin.jsonl").write_bytes(b"\xff\xfe\x00")
        failed = []
        ui.app.status.failed.connect(lambda what, why: failed.append(what))
        assert not ui.app.code.open_file(folder / "bin.jsonl")
        assert failed == ["Opening bin.jsonl"]
        assert ui.app.code.open_files() == []

    def test_a_new_file_opens_empty(self, ui, folder):
        editor = _open(ui, folder / "new.jsonl")
        assert editor.text == ""

    def test_state_changes_are_reported(self, ui, folder):
        events = []
        ui.app.code.stateChanged.connect(lambda: events.append(1))
        _open(ui, folder / "a.jsonl")
        assert events
        events.clear()
        assert ui.app.code.close_tab(folder / "a.jsonl")
        assert events
        assert ui.app.code.close_tab(folder / "a.jsonl")


class TestSave:
    def test_save_all(self, ui, folder):
        for name in ("a.jsonl", "b.jsonl"):
            editor = _open(ui, folder / name, 1)
            editor.replace_text("x" + editor.text)
        assert len(ui.app.code.dirty_files()) == 2
        assert ui.app.code.save_all()
        assert (folder / "a.jsonl").read_text().startswith("x")
        assert (folder / "b.jsonl").read_text().startswith("x")
        assert ui.app.code.dirty_files() == []

    def test_overwriting_a_changed_file_asks_and_overwrites_if_told(self, ui, folder, dialogs):
        editor = _open(ui, folder / "b.jsonl")
        editor.replace_text("mine")
        (folder / "b.jsonl").write_text("theirs")

        dialogs.answer = SAVE
        assert ui.app.code.save()

        assert dialogs.titles == ["Overwrite file?"]
        assert (folder / "b.jsonl").read_text() == "mine"

    def test_a_failed_save_is_reported(self, ui, folder, dialogs, monkeypatch):
        editor = _open(ui, folder / "b.jsonl")
        editor.replace_text("x")

        def fail():
            raise OSError("disk full")

        monkeypatch.setattr(ui.app.code.buffer_of(folder / "b.jsonl"), "save", fail)
        assert not ui.app.code.save()
        assert dialogs.titles == ["Save failed"] and "disk full" in dialogs.asked[0][1]
        assert ui.app.code.dirty_files() == [folder / "b.jsonl"]


class TestClose:
    @pytest.mark.parametrize("answer, closed, saved", [(SAVE, True, True), (DISCARD, True, False), (CANCEL, False, False)])
    def test_closing_a_changed_tab_asks(self, ui, folder, dialogs, answer, closed, saved):
        editor = _open(ui, folder / "b.jsonl")
        editor.replace_text("x" + B)
        dialogs.answer = answer

        assert ui.app.code.close_tab(folder / "b.jsonl") == closed

        assert (ui.app.code.open_files() == []) == closed
        assert (folder / "b.jsonl").read_text().startswith("x") == saved

    def test_close_all(self, ui, folder):
        _open(ui, folder / "a.jsonl")
        _open(ui, folder / "b.jsonl")
        assert ui.app.code.close_all()
        assert ui.app.code.open_files() == []


class TestChangesOnDisk:
    def test_what_is_reloaded_is_reported(self, ui, folder):
        editor = _open(ui, folder / "b.jsonl")
        (folder / "b.jsonl").write_text('{"page": 3}\n')
        assert ui.app.code.external_changes({folder / "b.jsonl"}) == {folder / "b.jsonl": DiskChange.RELOADED}
        assert editor.text == '{"page": 3}\n'
        assert ui.app.code.external_changes({folder / "a.jsonl"}) == {}

    def test_kept_changes_are_saved_without_asking(self, ui, folder, dialogs):
        editor = _open(ui, folder / "b.jsonl")
        editor.replace_text("mine")
        (folder / "b.jsonl").write_text("theirs")
        ui.app.code.external_changes({folder / "b.jsonl"})

        ui.app.code.keep_mine(folder / "b.jsonl")

        assert not ui.app.code.banner["shown"]
        assert ui.app.code.dirty_files()
        assert ui.app.code.save()
        assert dialogs.asked == []
        assert (folder / "b.jsonl").read_text() == "mine"

    def test_a_deleted_file_closes_a_clean_tab(self, ui, folder):
        _open(ui, folder / "b.jsonl")
        (folder / "b.jsonl").unlink()
        ui.app.code.external_changes({folder / "b.jsonl"})
        assert ui.app.code.open_files() == []

    def test_a_deleted_file_with_changes_keeps_the_tab_and_says_so(self, ui, folder, dialogs):
        editor = _open(ui, folder / "b.jsonl")
        editor.replace_text("mine")
        (folder / "b.jsonl").unlink()

        ui.app.code.external_changes({folder / "b.jsonl"})

        assert ui.app.code.open_files() == [folder / "b.jsonl"]
        assert "deleted" in ui.app.code.banner["text"]
        dialogs.answer = SAVE
        assert ui.app.code.save()
        assert (folder / "b.jsonl").read_text() == "mine"

    def test_reload_and_keep_of_files_that_are_not_open_do_nothing(self, ui, folder):
        ui.app.code.reload(folder / "nope")
        ui.app.code.keep_mine(folder / "nope")
        assert ui.app.code.open_files() == []


class TestMarkersAndCompletion:
    def test_markers_reach_open_and_later_opened_files(self, ui, folder):
        marker = SourceIssue(1, 0, 1, Severity.WARNING, "outside of the screen")
        code = ui.app.code
        _open(ui, folder / "a.jsonl")
        code.set_markers({folder / "a.jsonl": [marker], folder / "b.jsonl": [marker]})
        assert code.editor_of(folder / "a.jsonl").app_markers == [marker]
        _open(ui, folder / "b.jsonl")
        assert code.editor_of(folder / "b.jsonl").app_markers == [marker]
        code.set_markers({})
        assert code.editor_of(folder / "b.jsonl").app_markers == []

    def test_the_variables_of_the_completion_are_those_of_the_file(self, ui, folder):
        ui.app.code.variables = lambda path: [path.name + ".x"]
        editor = _open(ui, folder / "a.jsonl")
        assert editor.sources.variables() == ["a.jsonl.x"]


class TestStatusLine:
    def test_place_language_and_problems(self, ui, folder):
        code = ui.app.code
        editor = _open(ui, folder / "a.jsonl", line=2, column=3)
        assert "Ln 2, Col 4" in code.status and "JSONL" in code.status

        editor.set_text("{")
        ui.wait_until(lambda: "problem" in code.status)

        code.close_all(ask=False)
        assert code.status == ""


class TestFindBar:
    def test_replace_all_says_how_many_and_an_invalid_expression_says_so(self, ui, folder):
        editor = _open(ui, folder / "a.jsonl")
        code = ui.app.code
        code.openFind()
        code.setFind("page", False, False, False)
        code.replaceAll("side")
        assert editor.text.count("side") == 2
        assert "Replaced 2" in code.find["status"]

        code.setFind("(", True, False, True)
        assert code.find["status"] == "Invalid expression"

    def test_without_an_open_file_nothing_happens(self, ui):
        code = ui.app.code
        code.openFind()
        code.setFind("x", False, False, False)
        code.findStep(True)
        code.replaceOne("y")
        code.replaceAll("y")
        code.closeFind()
        assert not code.find["open"]

    def test_a_selected_word_becomes_the_search(self, ui, folder):
        editor = _open(ui, folder / "a.jsonl")
        code = ui.app.code
        editor.set_selection(0, len(editor.text))
        code.openFind()
        assert code.find["text"] == ""  # more than a word: not used
        code.closeFind()

        editor.set_selection(2, 6)
        code.openFind()
        assert code.find["text"] == "page"


class TestModes:
    def test_showing_the_source_keeps_a_mode_that_shows_it(self, ui):
        code = ui.app.code
        code.setMode("rendered")
        code.show_source()
        assert code.mode == "split"
        code.setMode("source")
        code.show_source()
        assert code.mode == "source"


class TestRenameId:
    def test_the_new_id_is_asked_for(self, ui, folder):
        editor = _open(ui, folder / "a.jsonl", line=1)
        asked = []
        ui.app.code.ask_new_id = lambda current: asked.append(current) or 5

        editor.renameRequested.emit()

        assert asked == [1]
        assert editor.text.startswith('{"page": 1, "id": 5}')
        assert ui.app.code.buffer_of(folder / "a.jsonl").is_dirty

    def test_cancelled_or_not_possible(self, ui, folder):
        code = ui.app.code
        editor = _open(ui, folder / "a.jsonl", line=1)
        code.ask_new_id = lambda current: None
        editor.renameRequested.emit()
        assert not code.dirty_files()

        code.ask_new_id = lambda current: 2
        editor.renameRequested.emit()
        assert "already used" in code.status
        assert not code.dirty_files()

        _open(ui, folder / "vars.yaml").renameRequested.emit()
        assert "plain number" in code.status

    def test_the_question_of_the_new_id(self, ui, dialogs):
        code = ui.app.code
        dialogs.texts = ["7", None, "x", "300"]
        assert code._ask_new_id(3) == 7
        assert dialogs.titles == ["Rename id"]
        assert code._ask_new_id(3) is None
        assert code._ask_new_id(3) is None and "Not an id" in code.status
        assert code._ask_new_id(3) is None and "0 to 254" in code.status

    def test_the_keys_and_the_menu_rename(self, ui, folder, dialogs):
        _open(ui, folder / "a.jsonl", line=1)
        dialogs.texts = ["9"]
        ui.focus("textEdit")
        ui.key(Qt.Key.Key_F6, Qt.KeyboardModifier.ShiftModifier)
        assert ui.app.code.current_editor.text.startswith('{"page": 1, "id": 9}')


class TestReferences:
    def test_ctrl_click_opens_the_referenced_file(self, ui, folder):
        boot = folder / "boot.cmd"
        editor = _open(ui, boot)

        editor.linkRequested.emit("b.jsonl")
        assert ui.app.code.current_file == folder / "b.jsonl"

        editor = _open(ui, boot)
        editor.linkRequested.emit("nope.jsonl")
        assert "L:/nope.jsonl" in ui.app.code.status
        assert ui.app.code.current_file == boot

    def test_ctrl_click_on_an_include_opens_the_part(self, ui, folder):
        editor = _open(ui, folder / "a.jsonl")

        editor.includeRequested.emit(f"{DEVICE_DIR}/b.jsonl")
        assert ui.app.code.current_file == folder / "b.jsonl"

        ui.app.code.current_editor.includeRequested.emit("parts/nope.jsonl")
        assert ui.app.code.status == "The file to include doesn't exist: parts/nope.jsonl"
        assert ui.app.code.current_file == folder / "b.jsonl"

    def test_hidden_folders_are_not_searched_for_links(self, ui, folder, cfg_root):
        (cfg_root / ".hidden").mkdir()
        (cfg_root / ".hidden" / "x.jsonl").write_text("{}\n")
        editor = _open(ui, folder / "a.jsonl")
        editor.linkRequested.emit("x.jsonl")
        assert ui.app.code.current_file == folder / "a.jsonl"


class TestObjectAtCursor:
    def test_moved_by_the_app_selects_nothing(self, ui, page):
        ui.app.tabs.editor.set_edit_mode(True)
        editor = _open(ui, page, 1)
        ui.focus("fileTabs")
        ui.settle()
        assert not editor.view.has_focus()

        editor.go_to(3, 0)

        assert ui.app.tabs.editor.selected == []

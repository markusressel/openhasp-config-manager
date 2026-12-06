"""
The Code view in the whole window, with what the draft and the disk add to it: a file that can't be read, the own save
that is no change on disk, changes made elsewhere, the problems and the errors of the directives marked in the text, the
variables offered by the completion, the open tabs remembered and the state file, and a template that uses an object
that is gone. The ports of the rest of `tests/gui/source_editor_window_test.py` that `code_view_test.py` doesn't check.
"""

import json

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from openhasp_config_manager.gui.domain.problems import Severity
from tests.gui.helpers import gui_state
from tests.gui.quick.code.conftest import PAGE
from tests.gui.quick.shared.helpers import find_object
from tests.helpers import DEVICE_DIR

CTRL = Qt.KeyboardModifier.ControlModifier


def _open(ui, path, line: int = 1, mode: str = "source"):
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode(mode)
    assert ui.app.code.open_file(path, line)
    ui.settle()
    return ui.app.code.editor_of(path)


class TestOpening:
    def test_a_file_that_is_no_text_is_reported(self, ui, cfg_root):
        failures = []
        ui.app.status.failed.connect(lambda description, error: failures.append(description))
        (cfg_root / "bad.jsonl").write_bytes(b"\xff\xfe")

        assert not ui.app.code.open_file(cfg_root / "bad.jsonl")

        assert failures == ["Opening bad.jsonl"]
        assert ui.app.code.open_files() == []


class TestDisk:
    def test_the_own_save_is_no_change_on_disk(self, make_window, page):
        ui = make_window(watch=True)
        _open(ui, page)
        ui.focus("textEdit")
        ui.type("x")

        # WHEN
        ui.key(Qt.Key.Key_S, CTRL)
        # (longer than the watcher waits)
        QTest.qWait(800)

        # THEN: no banner, nothing to save
        assert ui.app.code.dirty_files() == []
        assert not ui.app.code.banner["shown"] and not ui.shows("diskBanner")
        assert not ui.app.tabs.diskChanges.shown

    def test_an_open_file_follows_changes_made_elsewhere(self, make_window, page):
        ui = make_window(watch=True)
        _open(ui, page)

        page.write_text(PAGE.replace('"x": 10, "y": 20', '"x": 77, "y": 20'))

        ui.wait_until(lambda: '"x": 77' in ui.item("textEdit").property("text"), 5000)
        ui.wait_until(lambda: find_object(ui.app.tabs.session, 1)["x"] == 77, 5000)

    def test_changes_made_elsewhere_to_a_file_with_text_changes_conflict(self, make_window, page, cfg_root):
        ui = make_window(watch=True, state_file=True)
        editor = _open(ui, page)
        ui.focus("textEdit")
        ui.type("mine")

        page.write_text(PAGE.replace('"x": 10, "y": 20', '"x": 77, "y": 20'))

        ui.wait_until(lambda: ui.app.code.buffer_of(page.resolve()).conflict, 5000)
        ui.wait_until(lambda: ui.shows("diskBanner"))
        ui.wait_until(lambda: ((gui_state(cfg_root).get("editor") or {}).get("files") or [{}])[0].get("conflict"), 5000)
        assert editor.text == "mine" + PAGE


class TestMarkers:
    def test_problems_of_the_page_are_marked_at_their_line(self, make_window, page):
        # GIVEN: an object outside of the screen, in the third line of objects
        page.write_text(PAGE + '{"page": 1, "id": 3, "obj": "btn", "x": 470, "y": 0, "w": 100, "h": 20}\n')
        ui = make_window()

        # WHEN
        editor = _open(ui, page)

        # THEN
        ui.wait_until(lambda: editor.app_markers)
        [marker] = editor.app_markers
        assert marker.line == 4
        assert "outside of the screen" in marker.message
        assert [row["line"] for row in editor.gutter if row["severity"]] == [4]

    def test_errors_of_the_directives_are_marked_where_they_are(self, make_window, page):
        # GIVEN: written before the window loads the device
        page.write_text(PAGE + '{"!include": "common/nope.jsonl"}\n')
        ui = make_window()

        # WHEN
        editor = _open(ui, page)

        # THEN
        ui.wait_until(lambda: editor.app_markers)
        [marker] = editor.app_markers
        assert marker.line == PAGE.count("\n") + 1
        assert marker.severity == Severity.ERROR
        assert marker.message.endswith("The file to include doesn't exist: common/nope.jsonl")


class TestCompletion:
    def test_the_variables_of_the_files_of_the_device_are_offered(self, ui, page, cfg_root):
        # the variables a file of the draft can use, none for a file outside of it
        sync = ui.app.code.sync
        names = sync.variables_of_file(page.resolve())
        assert "key_also_present_in_device_vars" in names
        assert all(not name.startswith("{{") for name in names)
        assert sync.variables_of_file(page.parent / "other.jsonl") == []
        assert sync.variables_of_file(cfg_root / "nothing.yaml") == []

        # WHEN: a template typed in the text
        editor = _open(ui, page, 4)
        ui.focus("textEdit")
        ui.type('{"text": "{{ key_also')
        ui.key(Qt.Key.Key_Space, CTRL)

        # THEN: they are offered
        ui.wait_until(lambda: ui.shows("completionList"))
        assert editor.completion["words"] == ["key_also_present_in_device_vars"]
        ui.key(Qt.Key.Key_Return)
        assert editor.text.split("\n")[3].startswith('{"text": "{{ key_also_present_in_device_vars')


class TestSessionAndState:
    def test_open_files_are_remembered_and_opened_again_if_they_still_exist(self, ui, page):
        # GIVEN
        _open(ui, page)
        session = ui.app.ui_session.session
        assert (session.open_files, session.current_file) == ([f"{DEVICE_DIR}/editor.jsonl"], f"{DEVICE_DIR}/editor.jsonl")

        # WHEN: all closed
        ui.app.code.close_all(ask=False)
        # THEN
        assert session.open_files == []

        # WHEN: opened again, with a file that is gone
        session.open_files = [f"{DEVICE_DIR}/editor.jsonl", "gone.jsonl"]
        session.current_file = f"{DEVICE_DIR}/editor.jsonl"
        ui.app.code.sync.restore_open_files()

        # THEN
        assert ui.app.code.open_files() == [page.resolve()]
        assert ui.app.code.current_file == page.resolve()

    def test_the_state_file_describes_the_text_editor(self, make_window, page, cfg_root):
        ui = make_window(state_file=True)
        _open(ui, page, mode="split")
        ui.focus("textEdit")
        ui.type("{")

        # the state file may be written before the tab is in it ("files": [])
        ui.wait_until(lambda: ((gui_state(cfg_root).get("editor") or {}).get("files") or [{}])[0].get("dirty"), 5000)

        state = gui_state(cfg_root)
        assert state["editor"]["mode"] == "split"
        assert state["editor"]["current"] == f"{DEVICE_DIR}/editor.jsonl"
        [tab] = state["editor"]["files"]
        assert tab["file"] == f"{DEVICE_DIR}/editor.jsonl"
        assert tab["dirty"] is True and tab["conflict"] is False
        json.dumps(state)


class TestCursor:
    def test_the_cursor_selects_nothing_outside_of_an_object_or_in_a_file_without_objects(self, ui, page, cfg_root):
        ui.app.tabs.editor.set_edit_mode(True)

        # WHEN: the cursor moves on the empty line after the objects
        _open(ui, page, 4)
        ui.focus("textEdit")
        ui.key(Qt.Key.Key_End)
        # THEN
        assert ui.app.tabs.editor.selected == []

        # WHEN: it moves in a file without objects in the draft
        _open(ui, cfg_root / DEVICE_DIR / "boot.cmd")
        ui.focus("textEdit")
        ui.key(Qt.Key.Key_End)
        # THEN
        assert ui.app.tabs.editor.selected == []


class TestMistakesDoNotCrash:
    def test_a_template_that_uses_a_renamed_object_is_kept_as_written(self, ui, page):
        # GIVEN: the label positions itself relative to the button
        content = PAGE.replace('"x": 10, "y": 80', '"x": "{{ p1b1.x + 5 }}", "y": 80')
        page.write_text(content)
        ui.app.config.changedOnDisk.emit({page.resolve()})
        ui.wait_until(lambda: find_object(ui.app.tabs.session, 2).get("x") == 15)

        # WHEN: the button gets another id, so p1b1 is gone
        page.write_text(content.replace('"id": 1,', '"id": 7,'))
        ui.app.config.changedOnDisk.emit({page.resolve()})

        # THEN: the reload works, the template stays as written and is reported
        ui.wait_until(lambda: find_object(ui.app.tabs.session, 2).get("x") == "{{ p1b1.x + 5 }}")
        ui.wait_until(lambda: any("x is not a number" in problem.message for problem in ui.app.tabs.editor.problems))

"""
The backend of the Files view (`app.files`) without a window: what it shows of the active tab, selecting and opening
files, the target of new objects, "Edit the part", and the file operations with their questions (ported from
`tests/gui/file_tree_test.py` and `tests/gui/file_actions_test.py`).
"""

from pathlib import Path

import pytest

from openhasp_config_manager.gui.domain.files_view import COPY_PATH, EDIT_PART, NO_DEVICE_HINT, TARGET
from tests.gui.quick.support.dialogs import FakeDialogs
from tests.helpers import DEVICE_DIR


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    from tests.gui.helpers import create_editor_cfg_root

    return create_editor_cfg_root(tmp_path)


@pytest.fixture
def dialogs() -> FakeDialogs:
    return FakeDialogs()


@pytest.fixture
def app(make_app, cfg_root, dialogs):
    app = make_app(cfg_root, dialogs=dialogs)
    app.tabs.openDevice("test_device")
    assert app.tabs.active.loaded is not None
    return app


def _names(app) -> list:
    return [values["name"] for _key, values in app.files.tree.rows()]


class TestShown:
    def test_the_files_of_the_device_of_the_active_tab(self, make_app, cfg_root):
        app = make_app(cfg_root)
        assert app.files.hint == NO_DEVICE_HINT
        assert app.files.rows.count == 0

        app.tabs.openDevice("test_device")

        assert app.files.hint == ""
        assert _names(app) == ["test_device", "boot.cmd", "config.json", "editor.jsonl"]
        editor_row = dict(app.files.tree.rows())[str(cfg_root / DEVICE_DIR / "editor.jsonl")]
        # the only file of the device: new objects go into it; it has objects on the page shown (9)
        assert (editor_row["second"], editor_row["bold"], editor_row["tone"]) == ("p9", True, "accent")

    def test_show_all_is_remembered(self, make_app, cfg_root):
        first = make_app(cfg_root)
        first.tabs.openDevice("test_device")
        assert "home.cmd" not in _names(first)
        first.files.setShowAll(True)
        assert "home.cmd" in _names(first)

        second = make_app(cfg_root)
        second.tabs.openDevice("test_device")

        assert second.files.showAll is True
        assert "home.cmd" in _names(second)


class TestSelecting:
    def test_selecting_a_file_highlights_it_and_a_folder_ends_the_highlight(self, app, cfg_root):
        editor = app.tabs.editor
        [component] = editor.session.components

        app.files.select(str(cfg_root / DEVICE_DIR / "editor.jsonl"))
        assert editor.highlighted_component == component.key

        app.files.select(str(cfg_root / DEVICE_DIR))
        assert editor.highlighted_component is None
        assert app.files.current == str(cfg_root / DEVICE_DIR)

    def test_selecting_an_object_selects_its_file_without_highlighting_it(self, app, cfg_root):
        editor = app.tabs.editor
        revealed = []
        app.files.revealRequested.connect(revealed.append)
        app.files.setExpanded(str(cfg_root / DEVICE_DIR), False)
        editor.set_edit_mode(True)

        editor.select([editor.page_objects[0]])

        key = str(cfg_root / DEVICE_DIR / "editor.jsonl")
        assert app.files.current == key
        assert app.files.currentIndex == app.files.rows.keys().index(key)
        assert revealed == [key]
        assert editor.highlighted_component is None

    def test_opening_a_file_shows_it_in_the_code_view_and_a_folder_opens_and_closes(self, app, cfg_root):
        app.files.activate(str(cfg_root / DEVICE_DIR / "config.json"))
        assert app.code.revealed == (cfg_root / DEVICE_DIR / "config.json", 1)

        app.files.activate(str(cfg_root / DEVICE_DIR))
        assert _names(app) == ["test_device"]
        app.files.activate(str(cfg_root / DEVICE_DIR))
        assert len(_names(app)) == 4

    def test_the_arrows_open_and_close_folders_and_step_into_them(self, app, cfg_root):
        folder = str(cfg_root / DEVICE_DIR)

        assert app.files.stepOut(folder) == folder
        assert _names(app) == ["test_device"]
        assert app.files.stepIn(folder) == folder
        assert app.files.stepIn(folder) == str(cfg_root / DEVICE_DIR / "boot.cmd")
        assert app.files.stepOut(str(cfg_root / DEVICE_DIR / "boot.cmd")) == folder

        app.files.selectAt(99)
        assert app.files.current == str(cfg_root / DEVICE_DIR / "editor.jsonl")

    def test_type_ahead(self, app, cfg_root):
        app.files.selectAt(0)

        assert app.files.typeAhead("c") == str(cfg_root / DEVICE_DIR / "config.json")
        # typed in a row: the search goes on with both letters
        assert app.files.typeAhead("x") == ""


class TestMenu:
    def test_the_target_of_new_objects(self, app, cfg_root):
        other = cfg_root / DEVICE_DIR / "other.jsonl"
        other.write_text('{"page": 1, "id": 3, "obj": "label"}\n')
        (cfg_root / DEVICE_DIR / "boot.cmd").write_text("run L:/editor.jsonl\nrun L:/other.jsonl\n")
        app.tabs.reload_files({other})
        editor = app.tabs.editor
        editor_file = str(cfg_root / DEVICE_DIR / "editor.jsonl")

        app.files.act(TARGET, editor_file)

        assert editor.target_component == next(c.key for c in editor.session.components if c.path.name == "editor.jsonl")
        assert dict(app.files.tree.rows())[editor_file]["bold"] is True
        assert [entry["checked"] for entry in app.files.menu(editor_file) if entry["action"] == TARGET] == [True]

    def test_a_file_that_is_no_page_file_can_be_edited_as_a_part(self, app, cfg_root):
        part = cfg_root / DEVICE_DIR / "card.jsonl"
        part.write_text('{"id": 1, "obj": "label", "x": 0, "y": 0}\n')
        app.files.setShowAll(True)
        app.tabs.reload_files({part})

        app.files.act(EDIT_PART, str(part))

        assert app.tabs.active.is_part
        assert app.tabs.active.part == part

    def test_copy_path(self, app, cfg_root, qapp):
        from PyQt6.QtGui import QGuiApplication

        key = str(cfg_root / DEVICE_DIR / "boot.cmd")
        app.files.act(COPY_PATH, key)
        assert QGuiApplication.clipboard().text() == key

    def test_what_the_config_needs_cant_be_renamed_moved_or_deleted(self, app, cfg_root, dialogs):
        device = cfg_root / "devices" / "test_device"
        app.files.setShowAll(True)

        def reasons(path):
            return {entry.action: entry.reason for entry in app.files.tree.file_actions(path)}

        assert reasons(device)["rename"] == "The folder of a device is the device: its name is the name of the plate."
        assert reasons(device)["new_file"] is None
        assert reasons(device / "boot.cmd")["rename"] == "The plate runs boot.cmd by its name."
        assert reasons(device / "boot.cmd")["delete"] is not None
        assert reasons(device / "config.json")["move"] == "config.json holds the settings of the plate."
        assert reasons(cfg_root)["new_folder"] is not None
        assert set(reasons(device / "editor.jsonl").values()) == {None}
        # an entry that is off does nothing, also from its key
        app.files.rename(str(device / "boot.cmd"))
        assert dialogs.asked == []


class TestOperations:
    def test_a_rename_changes_the_run_line_and_the_pages_follow(self, app, cfg_root, dialogs):
        device = cfg_root / DEVICE_DIR
        dialogs.texts = ["pages.jsonl"]
        dialogs.answers = ["confirm"]
        followed = []
        app.code.follow = followed.append

        app.files.rename(str(device / "editor.jsonl"))

        assert (device / "boot.cmd").read_text() == "run L:/pages.jsonl\n"
        assert dialogs.titles == ["Rename", "Rename devices/test_device/editor.jsonl to pages.jsonl"]
        assert "Changes the references (L:/...) in: devices/test_device/boot.cmd." in dialogs.asked[1][1]
        assert "pages.jsonl" in _names(app) and "editor.jsonl" not in _names(app)
        assert [plan.moves for plan in followed] == [[(device / "editor.jsonl", device / "pages.jsonl")]]
        assert app.tabs.session.components[0].path.name == "pages.jsonl"

    def test_a_renamed_file_keeps_its_row_before_the_device_is_loaded_again(self, app, cfg_root, dialogs, monkeypatch):
        # GIVEN: the device loads in the background, after the tree was scanned again
        device = cfg_root / DEVICE_DIR
        monkeypatch.setattr(app.tabs, "reload_files", lambda paths: None)
        app.files.select(str(device / "editor.jsonl"))
        dialogs.texts = ["pages.jsonl"]
        dialogs.answers = ["confirm"]

        # WHEN
        app.files.rename(str(device / "editor.jsonl"))

        # THEN: still a page file of the draft (not hidden as "not used"), and still selected
        rows = dict(app.files.tree.rows())
        assert rows[str(device / "pages.jsonl")]["second"] == "p9"
        assert app.files.current == str(device / "pages.jsonl")

    def test_a_new_page_file_is_run_from_boot_cmd_and_opened(self, app, cfg_root, dialogs):
        device = cfg_root / DEVICE_DIR
        dialogs.texts = ["more.jsonl"]
        dialogs.answers = ["confirm"]

        app.files.act("new_file", str(device))

        assert (device / "more.jsonl").is_file()
        assert (device / "boot.cmd").read_text() == "run L:/editor.jsonl\nrun L:/more.jsonl\n"
        assert app.code.revealed == (device / "more.jsonl", 1)
        assert "more.jsonl" in _names(app)

    def test_a_new_page_file_that_boot_cmd_should_not_run(self, app, cfg_root, dialogs):
        device = cfg_root / DEVICE_DIR
        dialogs.texts = ["more.jsonl"]
        dialogs.answers = ["confirm"]
        dialogs.checked = False

        app.files.act("new_file", str(device))

        assert (device / "more.jsonl").is_file()
        assert (device / "boot.cmd").read_text() == "run L:/editor.jsonl\n"

    def test_a_new_folder_shows_at_once(self, app, cfg_root, dialogs):
        app.files.setShowAll(True)
        dialogs.texts = ["sub"]

        app.files.act("new_folder", str(cfg_root / DEVICE_DIR))

        assert (cfg_root / DEVICE_DIR / "sub").is_dir()
        # a folder without files only shows when they are all shown
        assert str(cfg_root / DEVICE_DIR / "sub") not in app.files.rows.keys()

    def test_nothing_changes_when_the_question_is_cancelled(self, app, cfg_root, dialogs):
        device = cfg_root / DEVICE_DIR
        dialogs.texts = ["pages.jsonl"]

        app.files.rename(str(device / "editor.jsonl"))

        assert (device / "editor.jsonl").is_file() and not (device / "pages.jsonl").exists()

    def test_files_with_unsaved_changes_of_the_draft_are_not_changed(self, app, cfg_root, dialogs):
        device = cfg_root / DEVICE_DIR
        session = app.tabs.session
        [component] = session.components
        session.set_source_value(session.working_objects[component.key][0], "x", 20)
        dialogs.texts = ["pages.jsonl"]
        dialogs.answers = ["confirm"]

        app.files.rename(str(device / "editor.jsonl"))

        assert dialogs.asked[-1][1] == "The draft has unsaved changes in files this changes. Save or revert the draft first."
        assert (device / "editor.jsonl").is_file()

    def test_the_plan_is_made_again_after_the_question(self, app, cfg_root, dialogs):
        # GIVEN: the draft gets changes while the question waits
        device = cfg_root / DEVICE_DIR
        session = app.tabs.session
        dialogs.texts = ["pages.jsonl"]
        dialogs.answers = ["confirm"]

        def meanwhile(title):
            if title.startswith("Rename devices"):
                [component] = session.components
                session.set_source_value(session.working_objects[component.key][0], "x", 20)

        dialogs.on_ask = meanwhile

        # WHEN
        app.files.rename(str(device / "editor.jsonl"))

        # THEN
        assert dialogs.asked[-1][1].startswith("The draft has unsaved changes")
        assert (device / "editor.jsonl").is_file()

    def test_a_draft_with_changes_blocks_changes_of_its_other_files_too(self, app, cfg_root, dialogs):
        # GIVEN: a second page file, and changes of the draft only in editor.jsonl
        device = cfg_root / DEVICE_DIR
        other = device / "other.jsonl"
        other.write_text('{"page": 1, "id": 3, "obj": "label"}\n')
        (device / "boot.cmd").write_text("run L:/editor.jsonl\nrun L:/other.jsonl\n")
        app.tabs.reload_files({other})
        session = app.tabs.session
        editor_file = next(component for component in session.components if component.path.name == "editor.jsonl")
        session.set_source_value(session.working_objects[editor_file.key][0], "x", 20)
        dialogs.texts = ["more.jsonl"]
        dialogs.answers = ["confirm"]

        # WHEN: the file without changes is renamed
        app.files.rename(str(other))

        # THEN: the draft couldn't follow it (it keeps its changes), so it is refused
        assert dialogs.asked[-1][1] == "The draft has unsaved changes in files this changes. Save or revert the draft first."
        assert other.is_file() and not (device / "more.jsonl").exists()

    @pytest.mark.parametrize("closed_at", ["Rename", "Rename devices/test_device/editor.jsonl to pages.jsonl"])
    def test_an_operation_stops_when_its_tab_closed_while_it_asked(self, app, cfg_root, dialogs, closed_at):
        device = cfg_root / DEVICE_DIR
        dialogs.texts = ["pages.jsonl"]
        dialogs.answers = ["confirm"]

        def meanwhile(title):
            if title == closed_at:
                app.tabs.close_device("test_device")

        dialogs.on_ask = meanwhile

        app.files.rename(str(device / "editor.jsonl"))

        assert (device / "editor.jsonl").is_file() and not (device / "pages.jsonl").exists()

    def test_a_new_file_is_not_run_from_the_boot_cmd_of_another_tab(self, app, cfg_root, dialogs):
        # GIVEN: the tab closes while the name is asked
        device = cfg_root / DEVICE_DIR
        dialogs.texts = ["more.jsonl"]
        dialogs.answers = ["confirm"]
        dialogs.on_ask = lambda title: app.tabs.close_device("test_device") if title == "New file" else None

        # WHEN
        app.files.act("new_file", str(device))

        # THEN
        assert not (device / "more.jsonl").exists()
        assert (device / "boot.cmd").read_text() == "run L:/editor.jsonl\n"

    def test_a_refused_operation_says_why_and_opens_the_line_to_change(self, app, cfg_root, dialogs):
        device = cfg_root / DEVICE_DIR
        dialogs.answers = ["open:0"]

        app.files.remove(str(device / "editor.jsonl"))

        [(title, text)] = dialogs.asked
        assert title == "Delete editor.jsonl: not possible"
        assert "<b>The device test_device couldn't load its pages anymore.</b>" in text
        assert (
            "<code>run L:/editor.jsonl</code><br><span style='color:@text_muted'>devices/test_device/boot.cmd:1</span>" in text
        )
        assert (device / "editor.jsonl").is_file()
        assert app.code.revealed == (device / "boot.cmd", 1)

    def test_a_delete_goes_to_the_trash(self, app, cfg_root, dialogs, monkeypatch):
        trashed = []
        monkeypatch.setattr(app.files.actions, "_trash", trashed.append)
        unused = cfg_root / DEVICE_DIR / "unused.cmd"
        unused.write_text("")
        dialogs.answers = ["confirm"]

        app.files.actions.delete(unused)

        assert trashed == [unused]
        assert dialogs.titles[-1].startswith("Delete")

    def test_a_move_asks_where_to(self, app, cfg_root, dialogs):
        unused = cfg_root / DEVICE_DIR / "unused.jsonl"
        unused.write_text("")
        dialogs.choices = ["common"]
        dialogs.answers = ["confirm"]

        app.files.actions.move(unused)

        assert dialogs.titles[0] == "Move"
        assert (cfg_root / "common" / "unused.jsonl").is_file()

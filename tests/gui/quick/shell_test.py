"""
The shell of the window in Qt Quick (`window/shell.py`) and its QML: the menus act on the active tab, the Edit menu
goes to the part with the focus, the Properties view follows the edit mode, closing asks about unsaved drafts, the tabs,
the status bar, the dialogs and the keys.
"""

import os
from pathlib import Path

import pytest
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtTest import QTest

from openhasp_config_manager.gui.domain.tokens import ThemeMode
from openhasp_config_manager.gui.quick import errors
from openhasp_config_manager.gui.quick.window.dialogs import CANCEL, DISCARD, OK, YES_CANCEL, Button
from tests.gui.helpers import wait_until
from tests.gui.quick.shared.helpers import find_object
from tests.gui.quick.shared.part_tabs_test import OTHER_DEVICE, two_devices
from tests.helpers import DEVICE_DIR, TEST_DEVICE, create_config_manager

SHOTS = os.environ.get("OHCM_SHOTS")
CTRL = Qt.KeyboardModifier.ControlModifier
SHIFT = Qt.KeyboardModifier.ShiftModifier
ALT = Qt.KeyboardModifier.AltModifier


def _shot(ui, name: str):
    if SHOTS:
        ui.grab(Path(SHOTS) / f"shell_{name}.png")


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    return two_devices(tmp_path)


@pytest.fixture
def make_window(async_loop, broker, sent, make_ui, cfg_root):
    def make(**deps):
        ui = make_ui(config_manager=create_config_manager(cfg_root), **deps)
        ui.app.tabs.openDevice(TEST_DEVICE)
        ui.wait_until(lambda: ui.app.tabs.editor.session is not None)
        ui.settle()
        return ui

    return make


@pytest.fixture
def ui(make_window):
    return make_window()


def _x(ui, obj_id: int = 1):
    return find_object(ui.app.tabs.session, obj_id)["x"]


class TestMenus:
    def test_edit_mode_opens_the_properties_and_they_follow_the_active_tab(self, ui):
        tools, tabs = ui.app.toolWindows, ui.app.tabs
        assert not tools.isOpen("properties_dock")

        # WHEN: Ctrl+E
        ui.key(Qt.Key.Key_E, CTRL)

        # THEN
        assert tabs.editor.edit_mode and tools.isOpen("properties_dock")
        assert ui.app.commands.checkedMap["edit_mode"]

        # WHEN: another device (in Interact mode), then back
        tabs.openDevice(OTHER_DEVICE)
        ui.settle()
        assert not tools.isOpen("properties_dock")
        tabs.activate(f"dev:{TEST_DEVICE}")
        ui.settle()

        # THEN
        assert tools.isOpen("properties_dock")

        # WHEN: closed by hand, Edit mode stays
        tools.close("properties_dock")
        assert tabs.editor.edit_mode

        # WHEN: Interact mode through the menu
        ui.app.commands.trigger("edit_mode")
        assert not tabs.editor.edit_mode and not tools.isOpen("properties_dock")

    def test_pages_snap_plate_and_zoom_act_on_the_active_editor(self, ui):
        commands, editor = ui.app.commands, ui.app.tabs.editor
        start = editor.current_index

        ui.key(Qt.Key.Key_G, CTRL)
        assert not editor.snap and not commands.checkedMap["snap"]
        ui.key(Qt.Key.Key_0, CTRL)
        assert not ui.app.preview.fits and not commands.checkedMap["zoom.fit"]
        commands.trigger("page.next")
        assert editor.current_index != start
        assert commands.enabledMap["plate.live"] and commands.enabledMap["plate.restore"]

    def test_the_theme_menu_switches_the_theme(self, ui):
        theme = ui.app.shell.theme
        assert ui.app.commands.checkedMap["theme.dark"]

        ui.app.commands.trigger("theme.light")

        assert theme.mode == ThemeMode.LIGHT and ui.app.commands.checkedMap["theme.light"]
        assert not ui.app.commands.checkedMap["theme.dark"]

    def test_the_keys_popover_lists_the_keys_of_the_menus(self, ui):
        ui.key(Qt.Key.Key_F1)

        popover = ui.object("keysPopover")
        assert popover.property("visible")
        sections = {section["title"]: section for section in ui.app.shell.keys}
        assert {"keys": "Ctrl+E", "text": "Edit mode"} in sections["Edit"]["items"]
        assert {"keys": "PgUp, PgDown", "text": "Previous, next page"} in sections["Page"]["items"]
        assert "Shift+F1" in [item["keys"] for item in sections["Help"]["items"]]
        # nothing is cut off (long lists of keys and texts wrap)
        labels = ui.items("keysPopover_keys") + ui.items("keysPopover_text")
        assert labels and not [label.property("text") for label in labels if label.property("truncated")]
        assert any(label.property("lineCount") > 1 for label in labels)
        _shot(ui, "keys")
        ui.key(Qt.Key.Key_Escape)
        assert not popover.property("visible")

    def test_about_shows_the_version_and_the_icon(self, ui):
        ui.app.commands.trigger("about")

        popover = ui.object("aboutPopover")
        assert popover.property("visible")
        about = ui.app.shell.about
        assert about["version"] and about["homepage"].startswith("https://github.com/")
        assert ui.item("about_version").property("text") == f"Version {about['version']}"
        assert "Python" in ui.item("about_runtime").property("text")
        # the icon file is found and drawn
        wait_until(lambda: ui.item("about_icon").property("implicitWidth") > 0)
        _shot(ui, "about")
        ui.key(Qt.Key.Key_Escape)
        assert not popover.property("visible")


class TestEditAndFocus:
    def test_undo_goes_to_the_editor_unless_the_focused_part_undoes_itself(self, ui):
        session, code = ui.app.tabs.session, ui.app.code
        session.set_source_value(find_object(session, 1), "x", 20)
        done = []
        code.edit = done.append
        code.set_editable(["undo", "redo"])

        # WHEN: the code part has the focus
        ui.focus("partScope_code")
        ui.key(Qt.Key.Key_Z, CTRL)

        # THEN: it undoes its own
        assert ui.app.shell.focusPart == "code"
        assert done == ["undo"] and _x(ui) == 20

        # WHEN: the preview has the focus
        ui.click("partScope_preview")
        ui.key(Qt.Key.Key_Z, CTRL)

        # THEN: the draft
        assert ui.app.shell.focusPart == "preview"
        assert _x(ui) == 10
        ui.key(Qt.Key.Key_Z, CTRL | SHIFT)
        assert _x(ui) == 20

    def test_undo_in_a_text_field_undoes_the_draft_and_copy_stays_the_fields(self, ui, tmp_path):
        # GIVEN: a view with a text field, and a change of the draft
        view = tmp_path / "Field.qml"
        view.write_text(
            "import QtQuick\nimport QtQuick.Controls\nimport Ohcm.Window\n"
            'PartScope {\n    part: "files"\n    TextField { objectName: "field"; width: 200 }\n}\n'
        )
        ui.app.toolWindows.provide("files_dock", view.as_uri())
        session = ui.app.tabs.session
        session.set_source_value(find_object(session, 1), "x", 20)
        ui.app.tabs.editor.set_edit_mode(True)
        ui.app.tabs.editor.select([find_object(session, 1)])
        assert ui.app.commands.enabledMap["copy"]

        # WHEN
        ui.focus("field")
        ui.type("abc")
        # through the window system, as a user types: the field is asked first (`ShortcutOverride`)
        QTest.keyClick(ui.window, Qt.Key.Key_Z, CTRL)
        ui.settle()

        # THEN: the draft, not the field
        assert _x(ui) == 10
        assert ui.text("field") == "abc"
        # the Edit menu's copy is the preview's, not this part's
        assert not ui.app.commands.enabledMap["copy"]

    def test_copy_and_paste_of_the_preview_work_on_the_selected_objects(self, ui):
        editor = ui.app.tabs.editor
        session = ui.app.tabs.session
        ui.key(Qt.Key.Key_E, CTRL)
        editor.select([find_object(session, 1)])
        before = len(editor.page_objects)

        ui.key(Qt.Key.Key_D, CTRL)

        assert len(editor.page_objects) == before + 1


class TestClosing:
    def test_closing_asks_about_unsaved_drafts(self, ui):
        session = ui.app.tabs.session
        session.set_source_value(find_object(session, 1), "x", 20)
        dialogs = ui.app.asker

        # WHEN: cancelled
        ui.app.commands.trigger("quit")

        # THEN
        assert dialogs.titles == ["Unsaved changes"]
        assert f"{TEST_DEVICE} (" in dialogs.asked[0][1]
        assert ui.window.isVisible()

        # WHEN
        dialogs.answer = DISCARD
        ui.app.commands.trigger("quit")

        # THEN
        ui.wait_until(lambda: not ui.window.isVisible())

    def test_opening_another_config_directory_asks_about_unsaved_drafts(self, ui, tmp_path):
        other = tmp_path / "other"
        (other / "devices").mkdir(parents=True)
        session = ui.app.tabs.session
        session.set_source_value(find_object(session, 1), "x", 20)
        dialogs = ui.app.asker
        switched = []
        ui.app.config.switchRequested.connect(switched.append)

        # WHEN: no config directory, then cancelled
        dialogs.directories = [str(tmp_path / "gone"), str(other)]
        ui.app.commands.trigger("open_dir")
        ui.app.commands.trigger("open_dir")

        # THEN
        assert dialogs.titles == [
            "Open config directory",
            "Can't open the config directory",
            "Open config directory",
            "Unsaved changes",
        ]
        assert switched == []

        # WHEN
        dialogs.answer = DISCARD
        ui.app.shell.open_directory(other)

        # THEN
        assert switched == [other]

    def test_quitting_on_a_signal_discards_the_drafts_without_asking(self, ui):
        session = ui.app.tabs.session
        session.set_source_value(find_object(session, 1), "x", 20)

        ui.app.shell.quit_discarding_drafts()

        ui.wait_until(lambda: not ui.window.isVisible())
        assert ui.app.asker.asked == []

    def test_closing_while_a_question_waits_answers_it_first(self, make_window):
        ui = make_window(dialogs=None)
        dialogs = ui.app.dialogs

        def close_while_asked():
            ui.wait_until(lambda: ui.shows("dialog_title"))
            ui.window.close()

        QTimer.singleShot(0, close_while_asked)

        # WHEN: a question waits, and the window is closed
        answer = dialogs.ask("Remove", "Remove p1b1?", YES_CANCEL)

        # THEN: the question was answered with its Esc, then the window closes (nothing unsaved)
        assert answer == CANCEL
        ui.wait_until(lambda: not ui.window.isVisible())

    def test_the_size_of_the_window_is_remembered(self, make_window):
        from PyQt6.QtCore import QSettings

        from openhasp_config_manager.gui.quick.window.geometry import SIZE_KEY

        ui = make_window()
        ui.window.resize(1100, 720)
        ui.app.commands.trigger("quit")
        ui.wait_until(lambda: not ui.window.isVisible())

        assert QSettings().value(SIZE_KEY) == "1100x720"


class TestShell:
    def test_reveal_opens_the_code_view_at_the_line(self, ui, cfg_root):
        path = cfg_root / DEVICE_DIR / "page.jsonl"
        ui.app.toolWindows.close("jsonl_dock")

        ui.app.shell.reveal(path, 2)

        assert ui.app.toolWindows.isOpen("jsonl_dock")
        assert ui.app.code.revealed == (path, 2)

    def test_an_error_no_code_caught_shows_in_the_status_bar(self, ui):
        try:
            raise ValueError("broken")
        except ValueError as ex:
            errors.report(type(ex), ex, ex.__traceback__)
        ui.settle()

        assert ui.app.statusBar.operation == {
            "text": "Unexpected error (see the log) failed: ValueError: broken",
            "role": "error",
            "details": "",
        }

    def test_the_status_bar_shows_the_device_the_page_and_unsaved_changes(self, ui):
        status = ui.app.statusBar
        assert ui.text("status_device") == TEST_DEVICE
        assert "Page 1" in ui.text("status_page") or "1" in ui.text("status_page")
        assert not ui.shows("status_dirty")

        session = ui.app.tabs.session
        session.set_source_value(find_object(session, 1), "x", 20)
        ui.settle()

        assert ui.shows("status_dirty") and status.dirty
        assert ui.app.shell.title.startswith("• ")
        ui.app.status.succeeded.emit("Saved 1 file")
        ui.settle()
        assert status.operation == {"text": "Saved 1 file", "role": "success", "details": ""}
        _shot(ui, "status")


class TestTabsBar:
    def test_tabs_are_activated_moved_and_closed(self, ui):
        tabs = ui.app.tabs
        tabs.openDevice(OTHER_DEVICE)
        ui.settle()
        assert tabs.activeId == f"dev:{OTHER_DEVICE}"

        # WHEN: a click on the first tab
        ui.click(f"tab_dev:{TEST_DEVICE}")
        assert tabs.activeId == f"dev:{TEST_DEVICE}"

        # WHEN: dragged behind the other
        first, second = ui.item(f"tab_dev:{TEST_DEVICE}"), ui.item(f"tab_dev:{OTHER_DEVICE}")
        ui.drag(ui.center(first), ui.center(second) + type(ui.center(second))(10, 0))
        assert [tab.name for tab in tabs.tabs] == [OTHER_DEVICE, TEST_DEVICE]
        _shot(ui, "tabs")

        # WHEN: a middle click, then the close button
        ui.click(f"tab_dev:{OTHER_DEVICE}", button=Qt.MouseButton.MiddleButton)
        assert [tab.name for tab in tabs.tabs] == [TEST_DEVICE]
        ui.click(f"tabClose_dev:{TEST_DEVICE}")
        assert tabs.tabs == []
        assert ui.text("centerMessage_title") == "Select a device"

    def test_delete_on_a_tab_closes_it_and_removes_no_object(self, ui):
        # GIVEN: a selected object, which *Remove* (Del) would remove
        editor, session = ui.app.tabs.editor, ui.app.tabs.session
        editor.set_edit_mode(True)
        editor.select([find_object(session, 1)])
        assert ui.app.commands.enabledMap["remove"]

        # WHEN: Del on the focused tab, through the window system (shortcuts are asked first)
        ui.focus(f"tab_dev:{TEST_DEVICE}")
        QTest.keyClick(ui.window, Qt.Key.Key_Delete)
        ui.settle()

        # THEN: the tab closed, without asking to remove the object
        assert ui.app.tabs.tabs == []
        assert ui.app.asker.titles == []

    def test_a_refused_live_preview_leaves_the_switch_off(self, ui):
        ui.app.plates.live_preview_refusal = lambda name: "Live preview runs on too many plates"

        ui.click("livePreview")

        assert ui.app.asker.titles == ["Live preview"]
        assert ui.item("livePreview").property("checked") is False

    def test_live_preview_turns_on_and_shows_in_the_tab(self, ui):
        ui.click("livePreview")

        assert ui.app.tabs.editor.plate.live
        assert ui.shows(f"tabLive_dev:{TEST_DEVICE}")
        assert ui.app.commands.checkedMap["plate.live"]


class TestDialogHost:
    @pytest.fixture
    def dialog_ui(self, async_loop, make_ui):
        return make_ui(dialogs=None)

    def _ask_then(self, ui, steps):
        def run():
            ui.wait_until(lambda: ui.shows("dialog_title"))
            steps()

        QTimer.singleShot(0, run)

    def test_enter_accepts_and_esc_rejects_and_the_focus_goes_back(self, dialog_ui):
        ui = dialog_ui
        dialogs = ui.app.dialogs
        ui.focus("tabsList")

        self._ask_then(ui, lambda: ui.key(Qt.Key.Key_Return))
        assert dialogs.ask("Remove", "Remove p1b1?", YES_CANCEL, detail="It is on page 1") == "yes"
        ui.settle()
        assert ui.item("tabsList").hasActiveFocus()

        self._ask_then(ui, lambda: ui.key(Qt.Key.Key_Escape))
        assert dialogs.ask("Remove", "Remove p1b1?", YES_CANCEL) == CANCEL

        def tab_to_cancel():
            ui.key(Qt.Key.Key_Tab)
            ui.key(Qt.Key.Key_Return)

        self._ask_then(ui, tab_to_cancel)
        assert dialogs.ask("Remove", "Remove p1b1?", YES_CANCEL) == CANCEL

    def test_the_keys_of_the_window_do_nothing_behind_a_question(self, make_window):
        # GIVEN: a change of the draft, and a question with a text field
        ui = make_window(dialogs=None)
        session = ui.app.tabs.session
        session.set_source_value(find_object(session, 1), "x", 20)
        seen = {}

        def press_keys():
            try:
                ui.type("2")
                # through the window system, as a user types (the field is asked first)
                QTest.keyClick(ui.window, Qt.Key.Key_E, CTRL)
                QTest.keyClick(ui.window, Qt.Key.Key_Z, CTRL)
                ui.settle()
                seen.update(edit_mode=ui.app.tabs.editor.edit_mode, x=_x(ui), field=ui.text("dialog_field"))
                QTest.keyClick(ui.window, Qt.Key.Key_F, ALT)
                ui.settle()
                seen["menu"] = ui.item("menuBar").property("open")
            finally:
                ui.app.dialogs.reject()

        self._ask_then(ui, press_keys)
        ui.app.dialogs.ask_text("New file", "Name", default="page")

        # THEN: neither Edit mode, nor the draft's undo, nor a menu; Ctrl+Z undid the field's typing
        assert seen == {"edit_mode": False, "x": 20, "menu": -1, "field": "page"}

    def test_text_choice_and_check_box(self, dialog_ui):
        ui = dialog_ui
        dialogs = ui.app.dialogs

        def type_name():
            _shot(ui, "dialog_text")
            ui.type("2")
            ui.key(Qt.Key.Key_Return)

        self._ask_then(ui, type_name)
        assert dialogs.ask_text("New file", "Name", default="page") == "page2"

        # a rename: the name without its extension is selected, typing replaces it
        self._ask_then(ui, type_name)
        assert dialogs.ask_text("Rename", "Name", default="page.jsonl", selected=4) == "2.jsonl"

        def choose_second():
            _shot(ui, "dialog_choice")
            ui.key(Qt.Key.Key_Down)
            ui.key(Qt.Key.Key_Return)

        self._ask_then(ui, choose_second)
        assert dialogs.choose("Instance", "Which one", ["first", "second"]) == "second"

        def check():
            _shot(ui, "dialog_check")
            ui.click("dialog_check")
            ui.click("dialog_ok")

        self._ask_then(ui, check)
        assert dialogs.ask_checked("Deploy", "Deploy?", (Button(OK, "Ok", "accept"),), check="Purge") == (OK, True)


@pytest.mark.skipif(not SHOTS, reason="only makes screenshots (OHCM_SHOTS=<dir>)")
@pytest.mark.parametrize("mode", [ThemeMode.DARK, ThemeMode.LIGHT])
def test_screenshots_of_the_window(make_window, mode):
    """Not a test: the screenshots to look at after a change of the look, in both themes."""
    ui = make_window(mode=mode, dialogs=None)
    ui.app.tabs.openDevice(OTHER_DEVICE)
    ui.wait_until(lambda: ui.app.tabs.editor.session is not None)
    ui.app.tabs.activate(f"dev:{TEST_DEVICE}")
    ui.app.tabs.session.set_source_value(find_object(ui.app.tabs.session, 1), "x", 11)
    ui.settle()
    _shot(ui, f"window_{mode.value}")

    ui.click("menubar_edit")
    ui.settle()
    _shot(ui, f"menu_{mode.value}")
    ui.key(Qt.Key.Key_Escape)

    def shoot_and_cancel():
        ui.settle()
        _shot(ui, f"dialog_{mode.value}")
        ui.key(Qt.Key.Key_Escape)

    TestDialogHost._ask_then(None, ui, shoot_and_cancel)
    ui.app.dialogs.ask("Revert", "Discard the changes of test_device?", YES_CANCEL, detail="2 files have changes")

    for tab in list(ui.app.tabs.tabs):
        assert ui.app.tabs.close_tab(tab)
    ui.settle()
    _shot(ui, f"center_{mode.value}")

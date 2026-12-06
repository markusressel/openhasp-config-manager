"""
Flows of the whole window: keys that a view takes itself (Ctrl+S in the code, Delete in the Files tree and in the bar of
the tabs), closing the window with unsaved changes, quitting by a signal, and what comes back after a restart (the tabs,
the open files, the layout, the theme). The widget window checks the same in `main_window_test.py`,
`source_editor_window_test.py` and `tool_window_rails_test.py`.
"""

from PyQt6.QtCore import QObject, QSettings, Qt

from openhasp_config_manager.gui.domain.tokens import ThemeMode
from openhasp_config_manager.gui.quick.app import close_window
from openhasp_config_manager.gui.quick.window.dialogs import DISCARD
from tests.gui.quick.flows.conftest import shot
from tests.gui.quick.shared.part_tabs_test import OTHER_DEVICE
from tests.helpers import DEVICE_DIR, TEST_DEVICE

CTRL = Qt.KeyboardModifier.ControlModifier


def _title(editor):
    return next(obj for obj in editor.page_objects if obj.get("id") == 1)


def _open_text(ui, path):
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("split")
    ui.app.code.open_file(path.resolve(), 1)
    ui.settle()


def _type_title(ui, text: str):
    editor = ui.app.tabs.editor
    if not editor.edit_mode:
        ui.app.commands.trigger("edit_mode")
    editor.select([_title(editor)])
    ui.click("field_text")
    ui.key(Qt.Key.Key_End)
    ui.type(text)


def test_ctrl_s_in_the_code_saves_its_text_and_the_draft_follows(ui, cfg_root):
    other = cfg_root / DEVICE_DIR / "other.jsonl"
    _open_text(ui, other)
    ui.focus("textEdit")
    ui.key(Qt.Key.Key_End)
    ui.key(Qt.Key.Key_Left)
    ui.key(Qt.Key.Key_Left)
    ui.type("!")
    assert ui.app.code.dirty_files() == [other.resolve()]

    # WHEN
    ui.key(Qt.Key.Key_S, CTRL)

    # THEN: the text is written (not the draft: Save of the File menu is for that), and the draft loads it
    assert '"Other!"' in other.read_text()
    assert ui.app.code.dirty_files() == []
    editor = ui.app.tabs.editor
    ui.wait_until(
        lambda: any(obj.get("text") == "Other!" for objects in editor.session.working_objects.values() for obj in objects)
    )


def test_delete_in_the_files_tree_deletes_the_file_after_asking(ui, cfg_root, monkeypatch):
    from openhasp_config_manager.gui.quick.files.file_actions import CONFIRM

    card = (cfg_root / DEVICE_DIR / "card.jsonl").resolve()
    trashed = []
    monkeypatch.setattr(ui.app.files.actions, "_trash", lambda path: (trashed.append(path), path.unlink()))
    ui.app.asker.answer = CONFIRM
    # a file no startup script runs: hidden until all files show
    ui.click("toolAction_files.show_all")
    ui.click("fileRow_card.jsonl")
    count = len(ui.app.tabs.editor.page_objects)

    ui.key(Qt.Key.Key_Delete)

    # THEN: asked, gone from the disk and the tree; the key removed no object of the draft
    assert ui.app.asker.titles == ["Delete devices/test_device/card.jsonl"], ui.app.asker.asked
    assert trashed == [card]
    ui.wait_until(lambda: not ui.find("fileRow_card.jsonl"))
    assert len(ui.app.tabs.editor.page_objects) == count


def test_delete_in_the_bar_of_the_tabs_closes_the_tab(make_window):
    ui = make_window()
    ui.click(f"device_{OTHER_DEVICE}")
    ui.wait_until(lambda: ui.app.tabs.activeId == f"dev:{OTHER_DEVICE}")
    ui.focus(f"tab_dev:{OTHER_DEVICE}")

    ui.key(Qt.Key.Key_Delete)

    assert ui.app.tabs.activeId == f"dev:{TEST_DEVICE}"
    assert ui.app.tabs.find(OTHER_DEVICE) is None


def test_closing_the_window_asks_about_the_draft_and_the_text(ui, cfg_root):
    _type_title(ui, "X")
    other = cfg_root / DEVICE_DIR / "other.jsonl"
    _open_text(ui, other)
    ui.focus("textEdit")
    ui.type("x")

    # WHEN: closed, cancelled
    ui.window.close()
    ui.settle()

    # THEN: it stays, after naming both
    [(title, text)] = ui.app.asker.asked
    assert title == "Unsaved changes" and TEST_DEVICE in text and "other.jsonl (text editor)" in text
    assert ui.window.isVisible()

    # WHEN: closed, discarding
    ui.app.asker.answers = [DISCARD]
    ui.window.close()
    ui.settle()

    # THEN
    assert not ui.window.isVisible()
    assert '"TitleX"' not in (cfg_root / DEVICE_DIR / "page.jsonl").read_text()


def test_quitting_by_a_signal_discards_without_asking(ui):
    _type_title(ui, "X")

    ui.app.shell.quit_discarding_drafts()
    ui.settle()

    assert not ui.window.isVisible()
    assert ui.app.asker.asked == []


def test_tabs_files_layout_and_theme_come_back_after_a_restart(make_window, cfg_root, tmp_path):
    settings = QSettings(str(tmp_path / "restart.ini"), QSettings.Format.IniFormat)
    ui = make_window(settings=settings)
    ui.click(f"device_{OTHER_DEVICE}")
    ui.wait_until(lambda: ui.app.tabs.activeId == f"dev:{OTHER_DEVICE}" and ui.app.tabs.editor.session is not None)
    ui.click(f"tab_dev:{TEST_DEVICE}")
    page = cfg_root / DEVICE_DIR / "page.jsonl"
    _open_text(ui, page)
    ui.app.toolWindows.open("logs_dock")
    ui.app.toolWindows.close("files_dock")
    ui.app.commands.trigger("theme.light")
    ui.settle()
    assert ui.app.shell.theme.mode == str(ThemeMode.LIGHT)

    # WHEN: closed and started again
    close_window(ui.engine, ui.app)
    # the theme as the app takes it: from the settings
    again = make_window(open=None, settings=settings, mode=None)
    tabs = again.app.tabs
    again.wait_until(lambda: [tab.id for tab in tabs.tabs] == [f"dev:{TEST_DEVICE}", f"dev:{OTHER_DEVICE}"])

    # THEN: the tabs with the same active one, the open file, the views, the theme
    again.wait_until(lambda: tabs.activeId == f"dev:{TEST_DEVICE}" and tabs.editor.session is not None)
    assert again.app.code.open_files() == [page.resolve()]
    tools = again.app.toolWindows
    assert tools.isOpen("logs_dock") and tools.isOpen("jsonl_dock") and not tools.isOpen("files_dock")
    assert again.app.shell.theme.mode == str(ThemeMode.LIGHT)
    assert not again.app.plates.is_live(TEST_DEVICE)
    again.grab(shot("restarted_light"))

    # WHEN: back to dark from the View menu
    again.app.commands.trigger("theme.dark")
    assert again.app.shell.theme.mode == str(ThemeMode.DARK)
    again.grab(shot("restarted_dark"))


def _entries(ui, menu: str) -> int:
    """:return: how many entries the menu has made"""
    title = ui.item(f"menubar_{menu}")
    found = title.findChild(QObject, f"menu_{menu}")
    assert found is not None
    return found.property("count")


def test_the_menus_are_made_when_they_first_open_and_end_with_the_window_without_a_warning(ui):
    # THEN: nothing of a menu is made before it opens (the first frame comes sooner)
    assert {menu["id"]: _entries(ui, menu["id"]) for menu in ui.app.commands.menus} == {
        menu["id"]: 0 for menu in ui.app.commands.menus
    }

    # WHEN: every menu opened once, and an entry checked from the menu
    for menu in ui.app.commands.menus:
        ui.click(f"menubar_{menu['id']}")
        assert _entries(ui, menu["id"]) > 0
        ui.key(Qt.Key.Key_Escape)
    ui.click("menubar_edit")
    ui.click("menu_edit_mode")

    # THEN: the entries follow the commands
    assert ui.app.commands.checkedMap["edit_mode"]
    ui.click("menubar_edit")
    assert ui.item("menu_edit_mode").property("checked") is True
    ui.key(Qt.Key.Key_Escape)
    # and the window closes without a warning of QML (the fixture fails the test on one): an entry made on first open
    # outlives its menu by a moment

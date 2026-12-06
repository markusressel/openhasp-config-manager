"""
The Files view in the window: the tree with the mouse and the keyboard, its context menu, the legend, the buttons below
it, and the questions of the file operations in the dialog of the window. `OHCM_SHOTS=<dir>` saves screenshots.
"""

import os
from pathlib import Path

import pytest
from PyQt6.QtCore import QPointF, Qt, QTimer

from openhasp_config_manager.gui.domain.tokens import ThemeMode
from tests.gui.quick.support.dialogs import FakeDialogs
from tests.gui.quick.ui import MOUSE
from tests.helpers import DEVICE_DIR

SHOTS = os.environ.get("OHCM_SHOTS")


def _shot(name: str):
    return Path(SHOTS) / name if SHOTS else None


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    from tests.gui.helpers import create_editor_cfg_root

    return create_editor_cfg_root(tmp_path)


@pytest.fixture
def open_ui(async_loop, broker, make_ui, cfg_root):
    """A window with the tab of the test device open."""
    from tests.helpers import create_config_manager

    def make(**deps):
        ui = make_ui(config_manager=create_config_manager(cfg_root), **deps)
        ui.app.tabs.openDevice("test_device")
        ui.settle()
        return ui

    return make


def _menu(ui):
    """The context menu of the tree (a popup: no item of the tree of items)."""
    from PyQt6.QtCore import QObject

    menu = ui.item("partScope_files").findChild(QObject, "fileMenu")
    assert menu is not None
    return menu


def _double_click(ui, name: str):
    item = ui.item(name)
    ui.wait_reachable(item)
    MOUSE.mouseDClick(ui.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, ui.center(item))
    ui.settle()


@pytest.mark.parametrize("mode", [ThemeMode.DARK, ThemeMode.LIGHT])
def test_the_tree_and_its_legend(open_ui, mode):
    ui = open_ui(mode=mode)

    assert [row.property("row")["name"] for row in ui.items("fileRow_editor.jsonl")] == ["editor.jsonl"]
    ui.grab(_shot(f"files_{mode}.png"))

    ui.click("toolAction_files.legend")

    assert ui.shows("filesLegend")
    ui.grab(_shot(f"files_legend_{mode}.png"))
    ui.click("toolAction_files.legend")
    assert not ui.app.files.legendShown


def test_show_all_from_the_header(open_ui):
    ui = open_ui()
    assert not ui.find("fileRow_home.cmd")
    # the eye is closed while the files the plate never uses are hidden, open while they show
    assert ui.item("toolAction_files.show_all").property("iconName") == "eye-off-outline"

    ui.click("toolAction_files.show_all")

    assert ui.app.files.showAll
    assert ui.item("toolAction_files.show_all").property("iconName") == "eye-outline"
    ui.item("fileRow_home.cmd")


def test_a_click_selects_and_highlights_a_double_click_opens(open_ui, cfg_root):
    ui = open_ui()
    editor = ui.app.tabs.editor

    ui.click("fileRow_editor.jsonl")

    assert ui.app.files.current == str(cfg_root / DEVICE_DIR / "editor.jsonl")
    assert editor.highlighted_component == editor.session.components[0].key
    assert ui.item("fileRow_editor.jsonl").property("selected") is True

    _double_click(ui, "fileRow_editor.jsonl")

    assert ui.app.code.revealed == (cfg_root / DEVICE_DIR / "editor.jsonl", 1)


def test_the_chevron_closes_a_folder(open_ui):
    ui = open_ui()
    folder = ui.item("fileRow_test_device")

    chevron = QPointF(folder.property("indent") + 12, folder.height() / 2)
    ui.click(folder, at=chevron)

    assert not ui.find("fileRow_editor.jsonl") or not ui.item("fileRow_editor.jsonl").isVisible()
    assert ui.app.files.rows.count == 1

    # a double click on it opens it once (not open and close again)
    at = folder.mapToScene(chevron).toPoint()
    MOUSE.mouseDClick(ui.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
    ui.settle()
    assert ui.app.files.rows.count == 4

    # a right click on it opens the menu of the folder
    ui.click(folder, at=chevron, button=Qt.MouseButton.RightButton)
    assert _menu(ui).property("visible")
    assert ui.app.files.rows.count == 4
    MOUSE.keyClick(ui.window, Qt.Key.Key_Escape)
    ui.settle()


def test_page_up_and_down_in_the_tree(open_ui):
    ui = open_ui()
    ui.click("fileRow_test_device")
    ui.key(Qt.Key.Key_PageDown)
    assert ui.app.files.currentIndex == ui.app.files.rows.count - 1
    ui.key(Qt.Key.Key_PageUp)
    assert ui.app.files.currentIndex == 0


@pytest.mark.parametrize("mode", [ThemeMode.DARK, ThemeMode.LIGHT])
def test_the_context_menu(open_ui, mode):
    dialogs = FakeDialogs()
    ui = open_ui(mode=mode, dialogs=dialogs)

    ui.click("fileRow_boot.cmd", button=Qt.MouseButton.RightButton)

    menu = _menu(ui)
    assert menu.property("visible")
    rename = ui.item("fileMenu_rename")
    # boot.cmd can't be renamed: the entry says why
    assert rename.property("enabled") is False
    assert rename.property("description") == "The plate runs boot.cmd by its name."
    ui.grab(_shot(f"files_menu_{mode}.png"))
    MOUSE.keyClick(ui.window, Qt.Key.Key_Escape)
    ui.settle()

    ui.click("fileRow_editor.jsonl", button=Qt.MouseButton.RightButton)
    ui.click("fileMenu_rename")

    assert dialogs.titles == ["Rename"]
    assert not _menu(ui).property("visible")


def test_the_context_menu_closes_before_its_question(open_ui):
    """The question of an entry waits for its answer: the menu must not stay open over it."""
    from openhasp_config_manager.gui.quick.window.dialogs import Dialogs

    ui = open_ui(dialogs=Dialogs())
    dialogs = ui.app.dialogs
    seen = []
    timer = QTimer()
    timer.setInterval(10)

    def look():
        if dialogs.dialog["open"]:
            timer.stop()
            ui.settle()
            focus = ui.window.activeFocusItem()
            seen.append((dialogs.dialog["title"], _menu(ui).property("visible"), focus.objectName() if focus else None))
            dialogs.answer("cancel")

    timer.timeout.connect(look)
    ui.click("fileRow_editor.jsonl", button=Qt.MouseButton.RightButton)
    timer.start()
    ui.click("fileMenu_rename")
    ui.wait_until(lambda: seen != [])

    assert seen == [("Rename", False, "dialog_field")]


def test_the_keyboard(open_ui, cfg_root):
    dialogs = FakeDialogs()
    ui = open_ui(dialogs=dialogs)
    device = cfg_root / DEVICE_DIR
    ui.click("fileRow_test_device")
    assert ui.app.files.current == str(device)

    ui.key(Qt.Key.Key_Down)
    assert ui.app.files.current == str(device / "boot.cmd")
    ui.type("e")
    assert ui.app.files.current == str(device / "editor.jsonl")
    ui.key(Qt.Key.Key_Return)
    assert ui.app.code.revealed == (device / "editor.jsonl", 1)
    # the file is opened for editing: its text has the focus (as in the widget window)
    ui.wait_until(lambda: ui.item("textEdit").hasActiveFocus())

    ui.click("fileRow_editor.jsonl")
    ui.key(Qt.Key.Key_F2)
    # Delete of the tree, not Edit > Remove of the window
    ui.key(Qt.Key.Key_Delete)
    assert dialogs.titles == ["Rename", "Delete editor.jsonl: not possible"]
    assert len(ui.app.tabs.editor.page_objects) == 2

    ui.key(Qt.Key.Key_Left)
    assert ui.app.files.current == str(device)
    ui.key(Qt.Key.Key_Left)
    assert ui.app.files.rows.count == 1
    ui.key(Qt.Key.Key_Right)
    assert ui.app.files.rows.count == 4

    ui.key(Qt.Key.Key_Menu)
    assert _menu(ui).property("visible")
    MOUSE.keyClick(ui.window, Qt.Key.Key_Escape)
    ui.settle()


def test_save_below_the_tree(open_ui, cfg_root):
    ui = open_ui()
    assert ui.item("fileButton_save").property("enabled") is False
    editor = ui.app.tabs.editor
    session = editor.session
    [component] = session.components
    with session.edit("Move"):
        session.set_source_value(session.working_objects[component.key][0], "x", 33)
    ui.settle()
    assert ui.item("fileButton_save").property("enabled") is True

    ui.click("fileButton_save")

    assert '"x": 33' in (cfg_root / DEVICE_DIR / "editor.jsonl").read_text()


@pytest.mark.parametrize("mode", [ThemeMode.DARK, ThemeMode.LIGHT])
def test_the_questions_in_the_dialog_of_the_window(open_ui, cfg_root, mode):
    from openhasp_config_manager.gui.quick.window.dialogs import Dialogs

    ui = open_ui(mode=mode, dialogs=Dialogs())
    dialogs = ui.app.dialogs
    seen = []

    def answer(shot: str, button: str):
        def look():
            ui.settle()
            seen.append(dialogs.dialog["title"])
            ui.grab(_shot(shot))
            dialogs.answer(button)

        QTimer.singleShot(0, look)

    answer(f"files_rename_{mode}.png", "cancel")
    ui.app.files.rename(str(cfg_root / DEVICE_DIR / "editor.jsonl"))
    answer(f"files_refusal_{mode}.png", "close")
    ui.app.files.remove(str(cfg_root / DEVICE_DIR / "editor.jsonl"))

    assert seen == ["Rename", "Delete editor.jsonl: not possible"]
    assert (cfg_root / DEVICE_DIR / "editor.jsonl").is_file()

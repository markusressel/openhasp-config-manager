"""
Floating tool windows of the Qt Quick window (`ToolFloatingWindow.qml`, `ToolWindows.setFloating`): a view in a window of
its own keeps its place open for another view, docks back into it, and is remembered; what is in it keeps working (the
focus and the Edit menu, the keys, its popups, `viewVisible`). Screenshots with
`OHCM_SHOTS`.
"""

import json
import os
from pathlib import Path

import pytest
from PyQt6.QtCore import QObject, QPoint, QPointF, QSettings, Qt
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQuick import QQuickItem, QQuickWindow
from PyQt6.QtTest import QTest

from openhasp_config_manager.gui.domain.tokens import ThemeMode
from openhasp_config_manager.gui.domain.tool_window_rails import LAYOUT_KEY
from tests.gui.quick.shared.helpers import page_object
from tests.gui.quick.ui import Ui
from tests.helpers import DEVICE_DIR, copy_test_config, create_config_manager

SHOTS = os.environ.get("OHCM_SHOTS")
CTRL = Qt.KeyboardModifier.ControlModifier

OBJECTS = '{"page": 9, "id": 1, "obj": "label", "text": "A", "x": 10}\n{"page": 9, "id": 2, "obj": "btn", "text": "B"}\n'


@pytest.fixture
def cfg(tmp_path) -> Path:
    return copy_test_config(
        tmp_path,
        {
            f"{DEVICE_DIR}/editor.jsonl": OBJECTS,
            f"{DEVICE_DIR}/boot.cmd": "run L:/home_page.jsonl\nrun L:/editor.jsonl\n",
        },
    )


@pytest.fixture
def editing(async_loop, broker, make_ui, cfg):
    """`editing(mode=...)`: the window with the test device open on page 9 in Edit mode (the Properties view is open)."""

    def make(mode: ThemeMode = ThemeMode.DARK) -> Ui:
        ui = make_ui(mode=mode, config_manager=create_config_manager(cfg))
        ui.app.tabs.openDevice("test_device")
        ui.wait_until(lambda: ui.app.tabs.editor.session is not None)
        editor = ui.app.tabs.editor
        editor.go_to_page(9)
        editor.set_edit_mode(True)
        ui.settle()
        return ui

    return make


def _shot(ui: Ui, name: str) -> None:
    if SHOTS:
        ui.grab(Path(SHOTS) / f"tool_windows_{name}.png")


def _window(name: str) -> QQuickWindow:
    """The window of a view that floated."""
    found = [window for window in QGuiApplication.allWindows() if window.objectName() == f"toolWindow_{name}"]
    assert len(found) == 1, f"{len(found)} windows of {name!r}"
    assert isinstance(found[0], QQuickWindow)
    return found[0]


def _floating(ui: Ui, name: str) -> Ui:
    """A `Ui` of the window of a floating view, once it shows."""
    window = _window(name)
    ui.wait_until(window.isExposed)
    ui.settle()
    return Ui(ui.app, ui.engine, window)


def _host_of(ui: Ui, name: str) -> str:
    """The place a view is shown in ("" while it is parked or floats)."""
    holder = ui.item(f"toolView_{name}").parentItem()
    return holder.objectName().removeprefix("hostBody_") if holder.objectName().startswith("hostBody_") else ""


def _popup(items, name: str) -> QObject:
    """A popup (no item of the tree: a QObject child of the item it is declared in)."""
    for item in items:
        found = item.findChild(QObject, name, Qt.FindChildOption.FindDirectChildrenOnly)
        if found is not None:
            return found
    raise AssertionError(f"no popup named {name!r}")


def _window_of_popup(popup: QObject) -> QQuickWindow:
    item = popup.property("contentItem")
    assert isinstance(item, QQuickItem)
    window = item.window()
    assert window is not None
    return window


def test_a_floating_view_keeps_its_place_open(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows

    # WHEN: the Code floats, with the button of its header
    ui.click("toolFloat_jsonl_dock")

    # THEN: in a window of its own, over the main window, its place closed
    floating = _floating(ui, "jsonl_dock")
    assert floating.window.isVisible()
    assert floating.window.transientParent() is ui.window
    assert floating.find("partScope_code") is not None
    assert ui.find("toolView_jsonl_dock") is None
    assert not ui.shows("side_bottom")
    assert tools.isOpen("jsonl_dock") and tools.isFloating("jsonl_dock")
    assert ui.item("railButton_jsonl_dock").property("checked") is True

    # WHEN: the mouse rests on a button of its header
    QTest.mouseMove(floating.window, floating.center(floating.item("toolHide_jsonl_dock")))

    # THEN: its tooltip shows in that window
    def tip_shows() -> bool:
        overlay = next(item for item in floating.all_items() if item.inherits("QQuickOverlay"))
        return any(child.isVisible() for child in overlay.childItems())

    floating.wait_until(lambda: floating.grab() is not None and tip_shows())

    # WHEN: the Page JSONL of its place opens
    ui.click("railButton_page_jsonl_dock")

    # THEN: both are open
    assert tools.isOpen("jsonl_dock") and tools.isOpen("page_jsonl_dock")
    assert _host_of(ui, "page_jsonl_dock") == "bottom_left"
    assert floating.window.isVisible()

    # WHEN: the Code is docked again, with the button of its header in its window
    floating.click("toolFloat_jsonl_dock")

    # THEN: it is the open view of its place again, its window hidden
    assert not floating.window.isVisible()
    assert _host_of(ui, "jsonl_dock") == "bottom_left"
    assert not tools.isOpen("page_jsonl_dock")
    assert ui.find("partScope_code") is not None


def test_float_and_dock_with_the_menu_of_a_view(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows
    view = ui.item("toolView_files_dock")
    where = view.mapToGlobal(QPointF(0, 0)).toPoint()
    size = (round(view.width()), round(view.height()))

    # WHEN: *Float* in the context menu of its button
    ui.click("railButton_files_dock", Qt.MouseButton.RightButton)
    ui.click("toolMenuFloat")

    # THEN: its window is where the view was, as large
    floating = _floating(ui, "files_dock")
    geometry = floating.window.geometry()
    assert (geometry.x(), geometry.y()) == (where.x(), where.y())
    assert (geometry.width(), geometry.height()) == size
    assert tools.isFloating("files_dock")

    # WHEN: the menu of its header, in its window
    floating.click("toolMore_files_dock")

    # THEN: it shows in that window
    menu = ui.object("toolWindowMenu")
    assert _window_of_popup(menu) is floating.window
    assert floating.item("toolMenuFloat").property("text") == "Dock"

    # WHEN: *Dock*
    floating.click("toolMenuFloat")

    # THEN: back in its place
    assert not tools.isFloating("files_dock")
    assert _host_of(ui, "files_dock") == "left_bottom"
    assert not floating.window.isVisible()


def test_a_view_dragged_out_of_the_window_floats_where_it_is_let_go(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows
    # room at its right on the screen (offscreen: 800 x 600), where the view is let go
    ui.window.resize(600, 450)
    ui.settle()
    title = ui.item("toolTitle_jsonl_dock")
    start = ui.center(title)
    end = QPoint(ui.window.width() + 100, start.y() - 200)

    def halfway():
        # a picture of the view follows the mouse, a note says what a drop does
        ui.wait_until(lambda: ui.grab() is not None and ui.shows("toolViewGhost"))
        assert ui.shows("toolFloatNote")
        _shot(ui, "dragging_out")

    # WHEN
    ui.drag(start, end, halfway=halfway)

    # THEN: it floats, its window where it was let go
    assert tools.isFloating("jsonl_dock")
    floating = _floating(ui, "jsonl_dock")
    drop = ui.window.mapToGlobal(QPointF(end)).toPoint()
    assert floating.window.y() == drop.y()
    assert floating.window.x() < drop.x() < floating.window.x() + floating.window.width()


def test_a_title_dragged_onto_a_rail_moves_the_view_there(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows
    right = ui.item("rail_right")
    end = right.mapToScene(QPointF(right.width() / 2, 10)).toPoint()

    ui.drag(ui.center(ui.item("toolTitle_files_dock")), end)

    assert tools.places["right_top"].buttons.keys() == ["files_dock", "properties_dock"]
    assert not tools.isFloating("files_dock")
    assert _host_of(ui, "files_dock") == "right_top"


def test_a_floating_view_is_remembered_across_a_restart(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows
    tools.open("logs_dock")
    ui.settle()
    tools.floatAt("logs_dock", 40, 50, 420, 300)
    floating = _floating(ui, "logs_dock")
    assert (floating.window.x(), floating.window.y()) == (40, 50)

    # WHEN: its window moves, and the main window closes
    floating.window.setGeometry(60, 70, 400, 280)
    ui.settle()
    ui.window.close()
    ui.settle()

    # THEN: its window hides with the main window, the view stays open and floating
    assert not floating.window.isVisible()
    stored = json.loads(QSettings().value(LAYOUT_KEY))
    assert stored["floating"] == ["logs_dock"]
    assert "logs_dock" in stored["open"]
    assert stored["windows"]["logs_dock"] == [60, 70, 400, 280]

    # WHEN: the app starts again
    again = make_ui()

    # THEN: the view floats in its window, where it was
    assert again.app.toolWindows.isFloating("logs_dock")
    window = next(
        window
        for window in QGuiApplication.allWindows()
        if window.objectName() == "toolWindow_logs_dock" and window is not floating.window
    )
    again.wait_until(window.isExposed)
    assert (window.x(), window.y(), window.width(), window.height()) == (60, 70, 400, 280)
    assert Ui(again.app, again.engine, window).find("toolView_logs_dock") is not None


def test_restore_default_layout_docks_every_view(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows
    ui.click("toolFloat_jsonl_dock")
    ui.click("toolFloat_files_dock")
    code, files = _floating(ui, "jsonl_dock"), _floating(ui, "files_dock")

    # WHEN
    ui.app.commands.trigger("layout.reset")
    ui.settle()

    # THEN
    assert not tools.isFloating("jsonl_dock") and not tools.isFloating("files_dock")
    assert not code.window.isVisible() and not files.window.isVisible()
    assert _host_of(ui, "jsonl_dock") == "bottom_left"
    assert _host_of(ui, "files_dock") == "left_bottom"
    assert tools.layout.windows == {}


def test_closing_the_window_closes_the_view(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows
    seen: list[tuple[str, bool]] = []
    tools.viewVisible.connect(lambda name, visible: seen.append((name, visible)) if name == "live_device_dock" else None)
    ui.click("railButton_live_device_dock")
    ui.click("toolFloat_live_device_dock")
    floating = _floating(ui, "live_device_dock")

    # THEN: it can be seen in its window (screenshots are taken)
    assert tools.isVisible("live_device_dock")

    # WHEN: its window is closed
    floating.window.close()
    ui.settle()

    # THEN: the view is closed (not seen any more), and floats still
    assert not tools.isOpen("live_device_dock")
    assert not tools.isVisible("live_device_dock")
    assert tools.isFloating("live_device_dock")
    assert seen[-1] == ("live_device_dock", False)

    # WHEN: its button opens it again
    ui.click("railButton_live_device_dock")

    # THEN: in its window again, with what it built
    floating = _floating(ui, "live_device_dock")
    assert floating.window.isVisible()
    assert floating.find("toolView_live_device_dock") is not None
    assert tools.isVisible("live_device_dock")
    assert seen[-1] == ("live_device_dock", True)


def test_the_focus_and_the_keys_of_the_edit_menu_in_a_floating_view(make_ui):
    ui = make_ui()
    code = ui.app.code
    done: list[str] = []
    code.edit = done.append
    code.set_editable(["undo", "redo"])
    ui.click("toolFloat_jsonl_dock")
    floating = _floating(ui, "jsonl_dock")

    # WHEN: a click into the Code view in its window
    floating.window.requestActivate()
    floating.wait_until(lambda: QGuiApplication.focusWindow() is floating.window)
    floating.click("partScope_code")

    # THEN: the Edit menu goes to it
    assert ui.app.shell.focusPart == "code"

    # WHEN: Ctrl+Z in that window, as a user types it
    QTest.keyClick(floating.window, Qt.Key.Key_Z, CTRL)
    ui.settle()

    # THEN: the part with the focus undoes
    assert done == ["undo"]

    # WHEN: the main window has the focus again, in the Files view
    ui.window.requestActivate()
    ui.wait_until(lambda: QGuiApplication.focusWindow() is ui.window)
    ui.focus("partScope_files")

    # THEN
    assert ui.app.shell.focusPart == "files"


def test_the_popups_of_a_floating_view_open_in_its_window(editing):
    ui = editing()
    editor = ui.app.tabs.editor
    editor.select([page_object(editor, 1)])
    ui.settle()
    # GIVEN: the popups were made while the view was docked: a template's suggestions, the help card
    row = ui.item("row_property/text")
    ui.click(next(item for item in _descendants(row) if item.objectName() == "template"))
    ui.wait_until(ui.item("template_text").hasActiveFocus)
    ui.type("a")
    suggestions = _popup(ui.all_items(), "suggestions")
    card = _popup(ui.all_items(), "helpCard")
    ui.wait_until(lambda: suggestions.property("opened"))
    assert _window_of_popup(suggestions) is ui.window
    ui.click("toolTitle_properties_dock")
    ui.wait_until(lambda: not suggestions.property("visible"))

    # WHEN: the view floats, and Shift+F1 in the field
    ui.click("toolFloat_properties_dock")
    floating = _floating(ui, "properties_dock")
    floating.window.requestActivate()
    floating.wait_until(lambda: QGuiApplication.focusWindow() is floating.window)
    floating.click("template_text")
    assert ui.app.shell.focusPart == "properties"
    floating.key(Qt.Key.Key_F1, Qt.KeyboardModifier.ShiftModifier)

    # THEN: the help card of the property, in the window of the view
    floating.wait_until(lambda: card.property("opened"))
    assert _window_of_popup(card) is floating.window
    assert floating.text("helpName") == "text"
    _shot(floating, "floating_help")
    floating.key(Qt.Key.Key_Escape)
    floating.wait_until(lambda: not card.property("visible"))

    # WHEN: typed into again
    floating.wait_until(floating.item("template_text").hasActiveFocus)
    floating.key(Qt.Key.Key_End)
    floating.type("b")

    # THEN: its suggestions show in the window of the view, inside it
    floating.wait_until(lambda: suggestions.property("opened"))
    assert _window_of_popup(suggestions) is floating.window
    item = suggestions.property("contentItem")
    assert item.mapToScene(QPointF(item.width(), 0)).x() <= floating.window.width()
    _shot(floating, "floating_suggestions")
    floating.key(Qt.Key.Key_Escape)


def _descendants(item: QQuickItem):
    stack = [item]
    while stack:
        current = stack.pop()
        yield current
        stack.extend(current.childItems())


@pytest.mark.parametrize("mode", [ThemeMode.DARK, ThemeMode.LIGHT])
def test_a_floating_view_has_the_theme(editing, mode):
    ui = editing(mode)
    ui.click("toolFloat_properties_dock")
    editor = ui.app.tabs.editor
    editor.select([page_object(editor, 1)])
    floating = _floating(ui, "properties_dock")

    # the colors and the font of the main window
    assert floating.window.color() == ui.window.color()
    assert floating.window.property("font").pointSizeF() == ui.window.property("font").pointSizeF()
    _shot(floating, f"floating_{mode.value}")
    _shot(ui, f"floating_main_{mode.value}")


def test_a_view_floating_at_a_place_off_the_screens_shows_on_one(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows
    tools.floatAt("logs_dock", -5000, -5000, 300, 200)

    floating = _floating(ui, "logs_dock")
    screen = QGuiApplication.primaryScreen().availableGeometry()
    assert screen.contains(floating.window.geometry().topLeft())


def test_float_and_dock_with_the_keyboard_keeps_the_focus(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows

    # WHEN: Space on *Float* in the header of the Files
    ui.focus("toolFloat_files_dock")
    ui.key(Qt.Key.Key_Space)

    # THEN: its window has the focus, on the same button
    floating = _floating(ui, "files_dock")
    floating.wait_until(lambda: QGuiApplication.focusWindow() is floating.window)
    assert floating.item("toolFloat_files_dock").hasActiveFocus()

    # WHEN: Space again (*Dock*)
    floating.key(Qt.Key.Key_Space)
    ui.settle()

    # THEN: docked, the main window has the focus again, on that button
    assert not tools.isFloating("files_dock")
    ui.wait_until(lambda: QGuiApplication.focusWindow() is ui.window)
    assert ui.item("toolFloat_files_dock").hasActiveFocus()


def _windows_of(name: str) -> list[QQuickWindow]:
    return [window for window in QGuiApplication.allWindows() if window.objectName() == f"toolWindow_{name}"]


def test_a_closed_floating_view_gets_no_window_until_it_opens(make_ui):
    ui = make_ui()
    tools = ui.app.toolWindows
    tools.setFloating("logs_dock", True)
    tools.close("logs_dock")
    ui.window.close()
    ui.settle()
    before = len(_windows_of("logs_dock"))

    # WHEN: the app starts again
    again = make_ui()

    # THEN: no window is made for the closed view, until it opens
    assert len(_windows_of("logs_dock")) == before
    again.app.toolWindows.open("logs_dock")
    again.wait_until(lambda: any(window.isExposed() for window in _windows_of("logs_dock")))
    assert len(_windows_of("logs_dock")) == before + 1

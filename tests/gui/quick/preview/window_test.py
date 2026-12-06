"""The preview in the window in Qt Quick: it shows the plate of the active tab, and the mouse and keys work on it."""

import os
from pathlib import Path

import pytest
from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QImage
from PyQt6.QtTest import QTest

from openhasp_config_manager.gui.domain.tokens import ThemeMode
from openhasp_config_manager.gui.plate.image import render_pages
from tests.gui.quick.preview.helpers import middle, plate_point, same

SHOTS = os.environ.get("OHCM_SHOTS")
"""A directory to save screenshots of the tests into, to look at them."""
NONE = Qt.KeyboardModifier.NoModifier
LEFT = Qt.MouseButton.LeftButton


def _shot(ui, name: str):
    return ui.grab(Path(SHOTS) / f"preview_{name}.png" if SHOTS else None)


def _movable_button(editor):
    return next(obj for obj in editor.page_objects if obj.get("obj") == "btn" and editor.is_movable(obj))


@pytest.mark.parametrize("mode", [ThemeMode.DARK, ThemeMode.LIGHT])
def test_the_preview_shows_the_plate_and_its_bars(make_window, mode):
    ui = make_window(mode=mode)
    ui.window.resize(1600, 1000)
    editor = ui.app.tabs.editor
    editor.goToPage(2)
    ui.settle()

    assert ui.shows("plateCanvas") and ui.shows("previewEditBar") and ui.shows("previewPageBar")
    assert ui.app.preview.view.editor is editor
    # the plate is fitted between the bars
    plate = ui.app.preview.view.plateRect
    canvas = ui.item("plateCanvas")
    assert plate.width() > 100 and plate.top() >= ui.item("previewEditBar").height()
    assert plate.bottom() <= canvas.height() - ui.item("previewZoomBar").height()
    image = _shot(ui, f"interact_{mode}")
    assert image.pixelColor(plate_point(ui, 1, 1)).name() == "#000000"

    # Edit mode: the object types to add, a selected object framed
    ui.app.commands.trigger("edit_mode")
    editor.select([_movable_button(editor)])
    ui.settle()
    assert ui.shows("widgetPicker")
    _shot(ui, f"edit_{mode}")


def test_edit_mode_selects_and_drags_an_object(ui):
    editor = ui.app.tabs.editor
    ui.app.commands.trigger("edit_mode")
    ui.settle()
    obj = _movable_button(editor)
    start = plate_point(ui, *middle(obj))

    # WHEN: a click on it
    QTest.mouseClick(ui.window, LEFT, NONE, start)
    ui.settle()
    # THEN
    assert [o is obj for o in editor.selected] == [True]

    # WHEN: it is dragged by 40 plate pixels, without snapping
    editor.set_snap(False)
    x, y = obj["x"], obj["y"]
    ui.drag(start, plate_point(ui, middle(obj)[0] + 40, middle(obj)[1]))

    # THEN: the draft has it there (give or take the rounding to points of the window), as one step
    moved = same(editor, obj)
    assert abs(moved["x"] - (x + 40)) <= 1 and moved["y"] == y
    assert editor.undoAction["text"].startswith("Undo Move")


def test_keys_nudge_the_selection_and_go_through_the_pages(ui):
    editor = ui.app.tabs.editor
    page = editor.page
    ui.app.commands.trigger("edit_mode")
    obj = _movable_button(editor)
    editor.select([obj])
    ui.focus("plateCanvas")
    x = obj["x"]

    ui.key(Qt.Key.Key_Right)
    ui.key(Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)

    assert same(editor, obj)["x"] == x + 11
    ui.key(Qt.Key.Key_PageDown)
    assert editor.page != page


def test_a_click_in_interact_mode_touches_the_plate(ui):
    editor = ui.app.tabs.editor
    assert not editor.edit_mode
    editor.goToPage(2)
    ui.settle()
    host = ui.app.preview.view.host
    target = next(item for item in host.editable_items() if item.obj_data.get("text") == "Button")
    point = plate_point(ui, *middle(target.obj_data))
    pressed = []

    QTest.mousePress(ui.window, LEFT, NONE, point)
    pressed.append(target.is_pressed)
    QTest.mouseRelease(ui.window, LEFT, NONE, point)
    ui.settle()

    assert pressed == [True] and not target.is_pressed


@pytest.mark.parametrize("page", [1, 2])
def test_the_plate_looks_like_the_preview_command_renders_it(ui, page):
    editor = ui.app.tabs.editor
    editor.goToPage(page)
    ui.settle()

    image = QImage.fromData(ui.app.preview.render_png(editor))
    rendered = render_pages(editor.session, editor.device, [page])[page]
    if SHOTS:
        image.save(str(Path(SHOTS) / f"preview_plate_{page}_window.png"))
        rendered.save(str(Path(SHOTS) / f"preview_plate_{page}_command.png"))

    assert image.size() == rendered.size()
    assert image.convertToFormat(rendered.format()) == rendered


def test_tab_goes_through_the_object_types_and_shows_the_one_it_reaches(ui):
    ui.window.resize(900, 520)
    ui.app.commands.trigger("edit_mode")
    ui.settle()
    buttons = [item for item in ui.all_items() if item.objectName().startswith("addObject_")]
    first, last = buttons[0], buttons[-1]
    first.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    ui.settle()

    # WHEN: Tab down to the last type
    for _ in range(len(buttons) - 1):
        ui.key(Qt.Key.Key_Tab)
    ui.settle()

    # THEN: it has the focus, inside the visible part of the list
    assert last.hasActiveFocus()
    flickable = last.parentItem().parentItem().parentItem()
    top = last.mapToItem(flickable, QPointF(0, 0)).y()
    assert 0 <= top and top + last.height() <= flickable.height()

    # WHEN: Space presses it
    count = len(ui.app.tabs.editor.page_objects)
    ui.key(Qt.Key.Key_Space)
    ui.settle()
    assert len(ui.app.tabs.editor.page_objects) == count + 1

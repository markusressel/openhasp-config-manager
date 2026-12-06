"""
The plate in the window in Qt Quick, with the mouse of a user: the ripple of a touch, the point of the plate under the mouse,
and the plate fitted between the floating bars at any width. Ported from `TestPagePreviewWidget` of
`tests/gui/openhasp_widgets_test.py`.
"""

import pytest
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtTest import QTest

from openhasp_config_manager.gui.qt.widgets.pagelayout.plate_scene import GRID_SIZE
from tests.gui.quick.preview.helpers import plate_point

LEFT = Qt.MouseButton.LeftButton
NONE = Qt.KeyboardModifier.NoModifier
BARS = ("previewEditBar", "previewPageBar", "previewZoomBar")


def _ripples(ui):
    return [(round(ripple.x), round(ripple.y)) for ripple in ui.app.preview.view._ripples]


def _beside_the_plate(ui):
    """:return: a point of the window on the canvas, left of the plate"""
    canvas = ui.item("plateCanvas")
    plate = ui.app.preview.view.plateRect
    assert plate.left() > 4
    return canvas.mapToScene(QPointF(plate.left() / 2, plate.center().y())).toPoint()


def _in_canvas(ui, name: str) -> QRectF:
    """:return: the rectangle of an item, in points of the canvas"""
    item = ui.item(name)
    return item.mapRectToItem(ui.item("plateCanvas"), QRectF(0, 0, item.width(), item.height()))


def test_a_click_in_interact_mode_starts_a_ripple_on_the_plate_only(ui):
    assert not ui.app.tabs.editor.edit_mode

    QTest.mouseClick(ui.window, LEFT, NONE, plate_point(ui, 100, 100))
    QTest.mouseClick(ui.window, LEFT, NONE, _beside_the_plate(ui))

    assert [(abs(x - 100) <= 1, abs(y - 100) <= 1) for x, y in _ripples(ui)] == [(True, True)]
    assert ui.app.preview.view._ripple_timer.isActive()


def test_fast_clicks_start_one_ripple_each(ui):
    point = plate_point(ui, 100, 100)

    # WHEN: a double click: like the mouse of a user, the second press comes as a press and then as a double click event
    QTest.mouseDClick(ui.window, LEFT, NONE, point)

    # THEN: one ripple per press, not one more for the double click event
    assert len(_ripples(ui)) == 2


def test_no_ripple_in_edit_mode(ui):
    ui.app.commands.trigger("edit_mode")
    ui.settle()

    QTest.mouseClick(ui.window, LEFT, NONE, plate_point(ui, 100, 100))

    assert _ripples(ui) == []


def test_the_mouse_dragged_in_interact_mode_is_a_finger_that_moves(ui):
    """The touches themselves are `touch_test.py`'s (through the plate); this is the mouse that drives them."""
    editor = ui.app.tabs.editor
    editor.goToPage(2)
    ui.settle()
    slider = next(obj for obj in editor.page_objects if obj.get("obj") == "slider")
    item = ui.app.preview.view.host.item_of(slider)
    y = slider["y"] + slider["h"] / 2

    # WHEN: pressed in the middle of the slider and dragged towards its end
    ui.drag(plate_point(ui, slider["x"] + slider["w"] / 2, y), plate_point(ui, slider["x"] + slider["w"] * 0.9, y))

    # THEN: the knob followed the finger, and stays where it was let go
    assert 85 <= item.data["val"] <= 95
    assert not ui.app.preview.view.host.is_pressing
    assert editor.session.source_of(slider)["val"] == 40


def test_the_point_under_the_mouse_is_on_the_grid_and_only_over_the_plate(ui):
    view = ui.app.preview.view
    editor = ui.app.tabs.editor

    def at(x: float, y: float):
        QTest.mouseMove(ui.window, plate_point(ui, x, y))
        ui.settle()
        return view.cursor_plate_position()

    assert editor.snap
    assert at(3 * GRID_SIZE + 1, 2 * GRID_SIZE - 1) == (3 * GRID_SIZE, 2 * GRID_SIZE)
    assert at(-5, 10) is None
    editor.set_snap(False)
    ui.settle()
    x, y = at(101, 53)
    # off the grid, up to the rounding of the zoomed view
    assert abs(x - 101) <= 1 and abs(y - 53) <= 1


@pytest.mark.parametrize("width", [1600, 0])
def test_the_fitted_plate_is_fully_visible_and_not_covered_by_the_floating_bars(ui, width):
    # GIVEN: a wide window, or one as narrow as it can be
    ui.window.resize(width or ui.window.minimumWidth(), 700)
    ui.settle()

    # WHEN
    ui.app.preview.edit("zoom_fit")
    ui.settle()

    # THEN: the plate and every bar show whole, and no bar is over the plate
    canvas = ui.item("plateCanvas")
    area = QRectF(0, 0, canvas.width(), canvas.height())
    plate = ui.app.preview.view.plateRect
    assert area.contains(plate)
    for name in BARS:
        bar = _in_canvas(ui, name)
        assert area.contains(bar), name
        assert not bar.intersects(plate), name

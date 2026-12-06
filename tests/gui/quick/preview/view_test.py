"""
The view of the plate of a tab (`PlateView`): zoom and fit, dragging (and what can't be dragged), the rubber band, snapping,
the screen of the plate and the state of touches. The mouse goes to the view directly, in points of the canvas.
"""

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage

from openhasp_config_manager.gui.domain.preview_zoom import MAX_ZOOM
from tests.gui.quick.preview.helpers import middle

LEFT = Qt.MouseButton.LeftButton
NONE = Qt.KeyboardModifier.NoModifier


def _on_page_2(ui):
    editor = ui.app.tabs.editor
    editor.goToPage(2)
    ui.settle()
    return editor, ui.app.preview.view


def _by_text(editor, text: str):
    return next(obj for obj in editor.page_objects if obj.get("text") == text)


def _drag(view, start, end, modifiers=NONE):
    """Drags from one plate point to another, in a few steps."""
    points = [view.transform.to_view(*start)]
    for step in (1, 2, 3, 4):
        points.append(
            view.transform.to_view(start[0] + (end[0] - start[0]) * step / 4, start[1] + (end[1] - start[1]) * step / 4)
        )
    view.press(*points[0], LEFT, modifiers)
    for point in points[1:]:
        view.move(*point, modifiers)
    view.release(*points[-1], LEFT)


@pytest.fixture
def editing(ui):
    editor, view = _on_page_2(ui)
    ui.app.commands.trigger("edit_mode")
    ui.settle()
    return editor, view


def test_an_object_whose_position_is_a_template_is_not_dragged_and_says_why_once(ui, editing):
    editor, view = editing
    templated = _by_text(editor, "T")
    reported = []
    editor.messageRequested.connect(lambda uid, text: reported.append(text))
    x = templated["x"]

    _drag(view, middle(templated), (middle(templated)[0] - 60, middle(templated)[1]))

    # THEN: selected, not moved, the reason shown once (next to the object), no step to undo
    assert [obj.get("text") for obj in editor.selected] == ["T"]
    assert _by_text(editor, "T")["x"] == x and len(reported) == 1
    assert view.message["shown"] and not editor.undoAction["enabled"]


def test_the_rubber_band_selects_the_objects_it_touches(ui, editing):
    editor, view = editing

    # a band over the button and the toggle (from the empty space below the bar)
    _drag(view, (5, 315), (150, 60))

    texts = {obj.get("text") for obj in editor.selected}
    assert {"Button", "Toggle"} <= texts and "T" not in texts

    # a click on the empty plate selects nothing
    view.press(*view.transform.to_view(470, 5), LEFT, NONE)
    view.release(*view.transform.to_view(470, 5), LEFT)
    assert editor.selected == []


def test_a_dragged_object_snaps_to_the_others_unless_alt_is_held(ui, editing):
    editor, view = editing
    button = _by_text(editor, "Button")
    editor.set_snap(True)
    view.set_zoom(2)

    # with Alt it moves freely
    _drag(view, middle(button), (middle(button)[0], middle(button)[1] + 13), Qt.KeyboardModifier.AltModifier)
    button = _by_text(editor, "Button")
    assert button["y"] == 63

    # without, it snaps: 13 px up is 50 again, the row of the toggle (and the grid of 8 px is near too, at 48)
    _drag(view, middle(button), (middle(button)[0], middle(button)[1] - 12))
    assert _by_text(editor, "Button")["y"] == 50


def test_an_object_dragged_with_a_locked_one_does_not_snap(ui, editing):
    editor, view = editing
    button, templated = _by_text(editor, "Button"), _by_text(editor, "T")
    editor.set_snap(True)
    view.set_zoom(2)
    editor.select([button, templated])

    # only the button moves (the other one's x is a template); as one of two selected, it doesn't snap (to 64)
    _drag(view, middle(button), (middle(button)[0], middle(button)[1] + 13))

    assert _by_text(editor, "Button")["y"] == 63


def test_the_mouse_on_a_floating_bar_is_not_over_the_plate(ui, editing):
    from PyQt6.QtCore import QPointF
    from PyQt6.QtTest import QTest

    editor, view = editing
    view.set_zoom(4)
    ui.settle()
    canvas = ui.item("plateCanvas")
    # the middle of the canvas between the bars (in a narrow window they take up more than half of it)
    free_middle = (canvas.property("topMargin") + canvas.height() - canvas.property("bottomMargin")) / 2
    middle_of_canvas = canvas.mapToScene(QPointF(canvas.width() / 2, free_middle)).toPoint()
    QTest.mouseMove(ui.window, middle_of_canvas)
    ui.settle()
    assert view.cursor_plate_position() is not None

    bar = ui.item("previewZoomBar")
    QTest.mouseMove(ui.window, bar.mapToScene(QPointF(2, 2)).toPoint())
    ui.settle()
    assert view.cursor_plate_position() is None


def test_zoom_ends_fitting_and_fit_brings_it_back(ui):
    view = ui.app.preview.view
    fitted = view.zoom
    assert view.fits and ui.app.preview.fits

    ui.app.preview.edit("zoom_in")
    assert view.zoom > fitted and not view.fits and not ui.app.preview.fits
    for _ in range(30):
        ui.app.preview.edit("zoom_in")
    assert view.zoom == MAX_ZOOM

    ui.app.preview.edit("zoom_fit")
    assert view.zoom == fitted and view.fits


def test_the_plate_is_darkened_like_its_screen(ui):
    editor = ui.app.tabs.editor
    view = ui.app.preview.view
    assert view.darkness == 0

    ui.app.plates.set_screen(editor.device.name, 50, True)
    half = view.darkness
    ui.app.plates.set_screen(editor.device.name, 100, False)

    assert 0 < half < view.darkness


def test_reset_puts_back_what_touches_changed(ui):
    editor, view = _on_page_2(ui)
    toggle = view.host.item_of(_by_text(editor, "Toggle"))
    point = view.transform.to_view(*middle(toggle.obj_data))
    before = toggle.data.get("val")

    view.press(*point, LEFT, NONE)
    view.release(*point, LEFT)
    assert toggle.data.get("val") != before

    ui.app.preview.edit("reset_interactions")
    assert toggle.data.get("val") == before


def test_render_png_is_the_plate_with_the_selection_in_edit_mode(ui, editing):
    editor, view = editing
    plate = QImage.fromData(ui.app.preview.render_png(editor))
    editor.select([_by_text(editor, "Button")])

    framed = QImage.fromData(ui.app.preview.render_png(editor))

    assert (plate.width(), plate.height()) == (480, 320)
    assert framed != plate


def test_a_nudge_of_a_locked_and_a_movable_object_moves_one_and_keeps_saying_why_not_the_other(ui, editing):
    editor, view = editing
    button, templated = _by_text(editor, "Button"), _by_text(editor, "T")
    x = button["x"]
    editor.select([button, templated])

    assert view.key(Qt.Key.Key_Right.value, NONE)

    # THEN: the button moved, and the message about the other one is still there after the draft changed
    assert _by_text(editor, "Button")["x"] == x + 1
    assert view.message["shown"] and "can't be moved" in view.message["text"]


def test_a_view_per_tab_and_none_left_of_the_editor_without_a_tab(ui):
    preview, tabs = ui.app.preview, ui.app.tabs
    # the spare editor without a tab became the editor of the tab: one view of it, which goes with the tab
    assert [view.editor for view in preview._views.values()] == [tabs.editor]

    tabs.close(tabs.active.id)
    ui.settle()

    assert [view.editor for view in preview._views.values()] == [tabs.editor] and preview.view.editor is tabs.editor

"""
The zoom bar of the preview in Qt Quick: its slider zooms the plate and follows the zoom changed otherwise, and the
plate is darkened like the screen of the plate. Ported from `tests/gui/page_layout_editor/view_test.py`
(`TestZoomSlider`, `TestScreenBrightness`).
"""

import math

import pytest
from PyQt6.QtCore import QPoint

from openhasp_config_manager.gui.domain.preview_zoom import MAX_ZOOM, MIN_ZOOM
from tests.gui.quick.preview.helpers import plate_point


def _drag_slider_to(ui, end: str):
    """Drags the zoom slider from its middle to beyond its `end` ("left" or "right")."""
    slider = ui.item("previewZoomSlider")
    start = ui.center(slider)
    beyond = QPoint(int(slider.width()), 0)
    ui.drag(start, start + beyond if end == "right" else start - beyond)


def test_the_slider_zooms_the_preview_and_follows_other_zoom_changes(ui):
    view = ui.app.preview.view
    slider = ui.item("previewZoomSlider")

    # WHEN: the slider is dragged to its ends
    _drag_slider_to(ui, "right")
    maximum, at_maximum = view.zoom, slider.property("value")
    _drag_slider_to(ui, "left")
    minimum = view.zoom

    # THEN
    assert (MIN_ZOOM, MAX_ZOOM) == (0.25, 8.0)
    assert maximum == pytest.approx(MAX_ZOOM) and at_maximum == 100
    assert minimum == pytest.approx(MIN_ZOOM) and slider.property("value") == 0
    assert not view.fits

    # WHEN: zoomed with the button
    ui.click("previewButton_zoom.in")
    # THEN: the slider follows
    assert slider.property("value") > 0

    # WHEN: fitted
    ui.click("previewButton_zoom.fit")
    # THEN
    assert view.fits
    assert 0 < slider.property("value") < 100
    assert slider.property("value") == round(100 * math.log(view.zoom / MIN_ZOOM) / math.log(MAX_ZOOM / MIN_ZOOM))


def _lightness(ui) -> int:
    # the middle of the plate
    width, height = ui.app.preview.view.host.plate.width(), ui.app.preview.view.host.plate.height()
    return ui.grab().pixelColor(plate_point(ui, width / 2, height / 2)).lightness()


def test_a_lower_brightness_darkens_the_plate_and_off_darkens_it_most(ui):
    # GIVEN: a white object over the whole plate
    editor = ui.app.tabs.editor
    editor.session.add_object(
        editor.session.components[0].key,
        {"page": 9, "id": 99, "obj": "btn", "x": 0, "y": 0, "w": 2000, "h": 2000, "bg_color": "#FFFFFF"},
    )
    editor.goToPage(9)
    ui.settle()
    plates, name = ui.app.plates, editor.device.name

    # WHEN
    full = _lightness(ui)
    plates.set_screen(name, 20, True)
    dim = _lightness(ui)
    plates.set_screen(name, 20, False)
    off = _lightness(ui)
    plates.set_screen(name, 100, True)
    back = _lightness(ui)

    # THEN
    assert full > dim > off
    assert back == full

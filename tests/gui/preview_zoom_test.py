"""Zoom and fit of the preview in Qt Quick, and the texts of its floating panels (Qt-free)."""

import pytest

from openhasp_config_manager.gui.domain.preview_overlays import problems_summary, short_instance
from openhasp_config_manager.gui.domain.preview_zoom import (
    FOCUS_MAX_ZOOM,
    MAX_ZOOM,
    MIN_ZOOM,
    PLATE_PADDING,
    ViewTransform,
    Viewport,
    clamp_offset,
    fit_plate,
    fit_rect,
    slider_position,
    slider_zoom,
    zoom_at,
)
from openhasp_config_manager.gui.domain.problems import Problem, Severity


def test_fitting_keeps_the_plate_between_the_bars_in_whole_pixels():
    view = Viewport(1000, 600, top=50, bottom=70)

    transform = fit_plate(480, 320, view)

    # the height between the bars decides: 480 / (320 + 2 * padding)
    assert transform.zoom == pytest.approx(480 / (320 + 2 * PLATE_PADDING))
    left, top, width, height = transform.rect_to_view((0, 0, 480, 320))
    assert top >= 50 and top + height <= 600 - 70
    assert abs(left + width / 2 - 500) <= 1
    assert isinstance(transform.offset_x, int) and isinstance(transform.offset_y, int)


def test_fitting_an_instance_of_a_part_zooms_in_at_most_so_far():
    view = Viewport(1000, 1000)

    transform = fit_rect((100, 100, 20, 20), view)

    assert transform.zoom == FOCUS_MAX_ZOOM
    x, y = transform.to_view(110, 110)
    assert (x, y) == (500, 500)


def test_zooming_at_a_point_keeps_the_plate_point_under_it():
    transform = ViewTransform(1.0, 10, 20)
    anchor = (210, 120)
    before = transform.to_plate(*anchor)

    zoomed = zoom_at(transform, 2.0, anchor)

    assert zoomed.zoom == 2.0
    assert zoomed.to_plate(*anchor) == pytest.approx(before, abs=0.5)
    assert zoom_at(transform, 100, anchor).zoom == MAX_ZOOM and zoom_at(transform, 0.001, anchor).zoom == MIN_ZOOM


def test_the_slider_is_logarithmic_and_goes_both_ways():
    assert slider_position(MIN_ZOOM) == 0 and slider_position(MAX_ZOOM) == 100
    # 1.0 is as far from 0.25 as 4.0 is from 1.0 (by factor), so 4.0 is twice as far along
    assert slider_position(4.0) == pytest.approx(2 * slider_position(1.0), abs=1)
    for zoom in (0.5, 1.0, 3.0):
        assert slider_zoom(slider_position(zoom)) == pytest.approx(zoom, rel=0.05)


def test_a_scrolled_plate_stays_in_view():
    view = Viewport(400, 300)

    # a plate that fits is centered whatever the offset
    small = clamp_offset(ViewTransform(0.5, -500, 900), 480, 320, view)
    assert small.rect_to_view((0, 0, 480, 320))[0] == 80
    # a larger one stops at its padded edge
    large = clamp_offset(ViewTransform(2.0, 5000, -5000), 480, 320, view)
    assert large.offset_x == PLATE_PADDING * 2
    assert large.offset_y + 320 * 2 + PLATE_PADDING * 2 == 300


def test_the_problems_panel_counts_errors_and_warnings():
    error, warning = Problem(Severity.ERROR, {}, "e"), Problem(Severity.WARNING, {}, "w")

    assert problems_summary([error, warning, warning]) == ("1 error, 2 warnings", Severity.ERROR)
    assert problems_summary([warning]) == ("1 warning", Severity.WARNING)


def test_an_instance_is_described_without_folders():
    assert short_instance("devices/test_device/page.jsonl:2 (id=30)") == "page.jsonl:2 (id=30)"
    assert short_instance("common/a.jsonl:1 > parts/tile.jsonl:3") == "a.jsonl:1 > tile.jsonl:3"

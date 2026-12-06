"""
Where the plate is in the preview and how large: the zoom, and the offset of the plate's top left corner in the view (in
whole pixels, so the plate is drawn sharp). Fitting keeps the rows of the floating bars above and below the plate free.
The preview in Qt Quick (`gui/quick/preview/view.py`) keeps one `ViewTransform` per tab.
"""

import math
from dataclasses import dataclass
from typing import Tuple

ZOOM_STEP = 1.25
MIN_ZOOM = 0.25
MAX_ZOOM = 8.0
# fitting the shown objects (part mode) zooms in at most this far: a small part stays recognizable as a part of the plate
FOCUS_MAX_ZOOM = 4.0
# the space around the shown objects when they are fitted, of their size
FOCUS_MARGIN = 0.15
# the space around the plate when it is fitted, in plate pixels
PLATE_PADDING = 16
# the positions of the zoom slider: every step zooms by the same factor
SLIDER_STEPS = 100

Rect = Tuple[float, float, float, float]
"""x, y, width, height"""


@dataclass(frozen=True)
class Viewport:
    """The size of the view, and the height of the rows of the floating bars at its top and bottom."""

    width: float
    height: float
    top: float = 0
    bottom: float = 0

    @property
    def available(self) -> float:
        """The height between the rows of the bars."""
        return max(1.0, self.height - self.top - self.bottom)


@dataclass(frozen=True)
class ViewTransform:
    """A plate pixel (x, y) is at (offset_x + x * zoom, offset_y + y * zoom) in the view."""

    zoom: float = 1.0
    offset_x: int = 0
    offset_y: int = 0

    def to_plate(self, x: float, y: float) -> Tuple[float, float]:
        return (x - self.offset_x) / self.zoom, (y - self.offset_y) / self.zoom

    def to_view(self, x: float, y: float) -> Tuple[float, float]:
        return self.offset_x + x * self.zoom, self.offset_y + y * self.zoom

    def rect_to_view(self, rect: Rect) -> Rect:
        x, y = self.to_view(rect[0], rect[1])
        return x, y, rect[2] * self.zoom, rect[3] * self.zoom


def clamp_zoom(zoom: float) -> float:
    return max(MIN_ZOOM, min(MAX_ZOOM, zoom))


def slider_position(zoom: float) -> int:
    """:return: the position of the zoom slider (0..SLIDER_STEPS) for a zoom, on a logarithmic scale"""
    return round(SLIDER_STEPS * math.log(clamp_zoom(zoom) / MIN_ZOOM) / math.log(MAX_ZOOM / MIN_ZOOM))


def slider_zoom(position: float) -> float:
    """:return: the zoom of a position of the zoom slider"""
    return MIN_ZOOM * (MAX_ZOOM / MIN_ZOOM) ** (max(0.0, min(SLIDER_STEPS, position)) / SLIDER_STEPS)


def _centered(rect: Rect, zoom: float, view: Viewport) -> ViewTransform:
    """The middle of `rect` in the middle of the view, between the rows of the bars."""
    x, y, width, height = rect
    return ViewTransform(
        zoom,
        round(view.width / 2 - (x + width / 2) * zoom),
        round(view.top + view.available / 2 - (y + height / 2) * zoom),
    )


def fit_plate(width: float, height: float, view: Viewport) -> ViewTransform:
    """:return: the plate (with `PLATE_PADDING` around it) as large as it fits between the bars, in the middle"""
    padded_width, padded_height = width + 2 * PLATE_PADDING, height + 2 * PLATE_PADDING
    zoom = max(0.01, min(view.width / padded_width, view.available / padded_height))
    return _centered((0, 0, width, height), zoom, view)


def fit_rect(rect: Rect, view: Viewport, margin: float = 8) -> ViewTransform:
    """
    :param rect: an area of the plate, e.g. the objects of an instance of a part
    :param margin: plate pixels around it, on top of `FOCUS_MARGIN`
    :return: the area as large as it fits between the bars (at most `FOCUS_MAX_ZOOM`), in the middle
    """
    x, y, width, height = rect
    around = max(width, height) * FOCUS_MARGIN + margin
    padded = (x - around, y - around, width + 2 * around, height + 2 * around)
    zoom = max(0.01, min(view.width / padded[2], view.available / padded[3], FOCUS_MAX_ZOOM))
    return _centered(padded, zoom, view)


def zoom_at(transform: ViewTransform, zoom: float, anchor: Tuple[float, float]) -> ViewTransform:
    """:return: the plate zoomed to `zoom` (limited), with the plate point under `anchor` (a point of the view) staying there"""
    zoom = clamp_zoom(zoom)
    plate_x, plate_y = transform.to_plate(*anchor)
    return ViewTransform(zoom, round(anchor[0] - plate_x * zoom), round(anchor[1] - plate_y * zoom))


def clamp_offset(transform: ViewTransform, width: float, height: float, view: Viewport) -> ViewTransform:
    """
    :return: the transform moved so the view shows the plate: along a side where the plate (with its padding) fits, in
        the middle (between the bars); where it is larger, no further than its padded edge
    """

    def axis(offset: float, size: float, start: float, length: float) -> int:
        content = (size + 2 * PLATE_PADDING) * transform.zoom
        padding = PLATE_PADDING * transform.zoom
        if content <= length:
            return round(start + (length - size * transform.zoom) / 2)
        return round(min(start + padding, max(start + length - (size * transform.zoom + padding), offset)))

    return ViewTransform(
        transform.zoom,
        axis(transform.offset_x, width, 0, view.width),
        axis(transform.offset_y, height, view.top, view.available),
    )

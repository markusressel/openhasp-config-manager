"""Helpers of the tests of the preview in Qt Quick: points of the plate in the window, objects of the page."""

from PyQt6.QtCore import QPoint, QPointF


def plate_point(ui, x: float, y: float) -> QPoint:
    """:return: the point of the window where a point of the plate is"""
    canvas = ui.item("plateCanvas")
    return canvas.mapToScene(QPointF(*ui.app.preview.view.transform.to_view(x, y))).toPoint()


def middle(obj) -> tuple:
    """:return: the middle of an object, on the plate"""
    return obj["x"] + obj["w"] / 2, obj["y"] + obj["h"] / 2


def same(editor, obj):
    """:return: the object of the page with the page and id of `obj` (after the page was built again)"""
    return next(o for o in editor.page_objects if o.get("page") == obj.get("page") and o.get("id") == obj.get("id"))

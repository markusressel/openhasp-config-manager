"""Helpers of the tests of the plate: a plate with objects, drawing them, touching them."""


def preview(*objects: dict, editing: bool = False):
    """:return: a plate (`PlateHost`) with the objects of a page, in Interact mode unless `editing`; `commands` are those it ran"""
    from openhasp_config_manager.gui.plate.host import PlateHost

    view = PlateHost()
    view.set_editing(editing)
    view.set_objects(list(objects))
    view.commands = []
    view.commandRequested.connect(view.commands.append)
    return view


def render(obj: dict, *others: dict):
    """Draw the objects (of one page) the way the preview does, on a black image."""
    from PyQt6 import QtCore, QtGui

    view = preview(obj, *others)
    image = QtGui.QImage(480, 320, QtGui.QImage.Format.Format_ARGB32)
    image.fill(QtGui.QColor("black"))
    painter = QtGui.QPainter(image)
    view.scene().render(painter, QtCore.QRectF(0, 0, 480, 320), QtCore.QRectF(0, 0, 480, 320))
    painter.end()
    return image


def painted(image) -> int:
    """:return: the number of pixels that are not black"""
    black = 0xFF000000
    return sum(1 for x in range(image.width()) for y in range(image.height()) if image.pixel(x, y) != black)


def widget(view, object_id: int):
    from openhasp_config_manager.gui.plate.items.editable_widget import EditableWidget

    return next(item for item in view.scene().items() if isinstance(item, EditableWidget) and item.data.get("id") == object_id)


def flush():
    """Commands are run from the event loop, not inside of the touch."""
    from PyQt6 import QtCore

    QtCore.QCoreApplication.processEvents()


def tap(view, x, y, now=0.0):
    view._indev.press((x, y), now)
    view._indev.release((x, y))
    flush()


BUTTON = {"page": 1, "id": 1, "obj": "btn", "x": 10, "y": 10, "w": 100, "h": 50, "text": "Go"}


DROPDOWN = {"page": 1, "id": 6, "obj": "dropdown", "x": 10, "y": 10, "w": 200, "h": 40, "options": "One\nTwo\nThree", "val": 1}


def lift(view, x, y):
    view.finger((x, y), 0.0)
    view._indev.release((x, y))
    flush()


def center(item, rect):
    point = item.mapToScene(rect.center())
    return point.x(), point.y()

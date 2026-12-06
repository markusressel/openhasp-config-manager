"""
The plate of the preview in Qt Quick without a view: the items of the objects of a page in a scene (the same items as the
widget window's, `PlateObjects`), what touching them changed, and the finger of Interact mode. `PlateView` (`view.py`)
shows it, zoomed, and turns the mouse into a finger or into edits; `PlateCanvas` (`canvas.py`) paints it.

The scene is only a holder of the items and their painting: nothing is selected or moved in it (selecting and dragging
are `PlateView`'s), and it gets no mouse events.
"""

import time
from typing import Dict, Optional

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, pyqtSignal

from openhasp_config_manager.gui.domain.interaction import Point
from openhasp_config_manager.gui.qt.widgets.pagelayout.openhasp_widgets.editable_widget import EditableWidget
from openhasp_config_manager.gui.qt.widgets.pagelayout.plate_objects import PlateObjects
from openhasp_config_manager.gui.qt.widgets.pagelayout.plate_scene import PlateScene
from openhasp_config_manager.openhasp_client.model.device import Device

DEFAULT_SCREEN_WIDTH = 480
DEFAULT_SCREEN_HEIGHT = 320
# how often the plate looks whether a finger rests on an object for a long press
TOUCH_TICK_MS = 50
EDIT = "edit"
"""The mode in which objects are selected and moved instead of touched (`PreviewMode.Edit` of the widget window)."""


class PlateHost(QObject, PlateObjects):
    """See the module. The items know it as their `parent_widget`."""

    # a command that touching an object ran (the `action` of a button), e.g. `page next`
    commandRequested = pyqtSignal(str)
    # something of the plate needs painting again
    changed = pyqtSignal()

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._init_plate_objects()
        self._editing = False
        self._scene = PlateScene(self)
        # snapping is `PlateView`'s: the items are moved by it, not by a drag in the scene
        self._scene.snap_enabled = False
        self._scene.setSceneRect(0, 0, DEFAULT_SCREEN_WIDTH, DEFAULT_SCREEN_HEIGHT)
        self._scene.changed.connect(lambda _rects: self.changed.emit())
        # a finger that rests on an object long-presses it
        self._touch_timer = QTimer(self)
        self._touch_timer.setInterval(TOUCH_TICK_MS)
        self._touch_timer.timeout.connect(lambda: self._indev.tick(time.monotonic()))

    def scene(self) -> PlateScene:
        return self._scene

    @property
    def is_editing(self) -> bool:
        return self._editing

    @property
    def plate(self) -> QRectF:
        """The screen of the plate, in its pixels."""
        return self._scene.sceneRect()

    # --- what it shows ---

    def set_device(self, device: Device):
        """The plate of a device: its screen size, images and fonts."""
        screen = device.config.openhasp_config_manager.device.screen
        self.set_screen_size(screen.width, screen.height)
        self.set_device_files(device)

    def set_screen_size(self, width: int, height: int):
        if self._scene.sceneRect() != QRectF(0, 0, width, height):
            self._scene.setSceneRect(0, 0, width, height)
            self.changed.emit()

    def set_objects(self, objects):
        self.objects = objects
        self.load_objects()
        self.changed.emit()

    def set_editing(self, editing: bool):
        """Edit mode (objects are selected and moved) or Interact mode (they are touched). Edit shows the draft again."""
        self._editing = editing
        if editing:
            self.reset_interactions()
        for item in self.editable_items():
            self._update_flags(item)
        self.changed.emit()

    def set_mode(self, mode: str):
        """`set_editing` with the modes of the widget window (`PreviewMode`): "edit" or "interact"."""
        self.set_editing(mode == EDIT)

    def refresh_items(self):
        """Draw all objects again, e.g. after the edit of an object changed those with templates that refer to it."""
        for item in self.editable_items():
            item.refresh()
        # a `parentid` may have changed
        self._nest_items()
        self.refresh_flags()

    def refresh_flags(self):
        """Ask the movable and selectable predicates again (e.g. a position changed from a template to pixels)."""
        for item in self.editable_items():
            self._update_flags(item)

    def set_focus(self, is_shown):
        """Show only some of the objects (e.g. those of an instance of a part); None shows all of them again."""
        self._is_shown = is_shown
        self._apply_focus()
        self.changed.emit()

    def focus_rect(self) -> Optional[QRectF]:
        """:return: the area of the plate the shown objects cover (see `set_focus`), None if all objects are shown or none"""
        return self._focus_rect()

    def reset_interactions(self):
        """Forget what touching the objects changed: they show the draft again."""
        self._touch_timer.stop()
        self._indev.cancel()
        self.runtime.clear()
        for item in self.editable_items():
            item.refresh()
        self.changed.emit()

    # --- the items ---

    def item_of(self, obj: Dict) -> Optional[EditableWidget]:
        """:return: the item of an object of the page (by identity)"""
        return next((item for item in self.editable_items() if item.obj_data is obj), None)

    def item_at(self, point: QPointF) -> Optional[EditableWidget]:
        """:return: the topmost shown object at a point of the plate (also where a child item of it, e.g. its text, is)"""
        for found in self._scene.items(point, Qt.ItemSelectionMode.IntersectsItemShape, Qt.SortOrder.DescendingOrder):
            item = found
            while item is not None and not isinstance(item, EditableWidget):
                item = item.parentItem()
            if item is not None and item.isVisible():
                return item
        return None

    def items_at(self, point: QPointF):
        """:return: the shown objects at a point of the plate, the topmost first"""
        result = []
        for found in self._scene.items(point, Qt.ItemSelectionMode.IntersectsItemShape, Qt.SortOrder.DescendingOrder):
            item = found
            while item is not None and not isinstance(item, EditableWidget):
                item = item.parentItem()
            if item is not None and item.isVisible() and not any(item is other for other in result):
                result.append(item)
        return result

    # --- the finger (Interact mode) ---

    @property
    def is_pressing(self) -> bool:
        return self._indev.is_pressing

    def touch(self, point: Point) -> bool:
        """
        The mouse presses or drags: it is a finger on the plate, kept on the screen (a finger can't leave it).
        :return: whether it touches (a press beside the plate doesn't)
        """
        plate = self.plate
        if not self._indev.is_pressing and not plate.contains(QPointF(*point)):
            return False
        self.finger(self._on_screen(point), time.monotonic())
        self._touch_timer.start()
        self.changed.emit()
        return True

    def lift(self, point: Point):
        """The mouse lets go: the finger leaves the plate."""
        self._touch_timer.stop()
        self._indev.release(self._on_screen(point))
        self.changed.emit()

    def _on_screen(self, point: Point) -> Point:
        plate = self.plate
        x, y = point
        return min(max(x, plate.left()), plate.right() - 1), min(max(y, plate.top()), plate.bottom() - 1)

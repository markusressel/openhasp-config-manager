"""
The objects of the plate preview without a view: the items of the objects of a page in a `PlateScene`, nested on their
tabs, what touching them changed (`RuntimeState`, through the input device `Indev`), the groups that follow each other,
the commands of their `action`s, which objects are dimmed or shown, and the image and font files of the device.

Shared by the preview of the widget window (`PagePreviewWidget`, a `QGraphicsView`) and the one in Qt Quick
(`gui/quick/preview/plate.py`, `PlateHost`), which paint the same items. Neither imports a widget here: the items are
`QGraphicsObject`s of a scene.
"""

import html
import logging
from pathlib import Path
from typing import Callable, Dict, List, Optional

from PyQt6 import QtCore
from PyQt6.QtCore import QRectF, Qt

from openhasp_config_manager.gui.domain.interaction import Indev, Point, RuntimeState, is_clickable, object_key
from openhasp_config_manager.gui.domain.preview_images import find_image_file
from openhasp_config_manager.gui.domain.tabs import tab_of
from openhasp_config_manager.gui.domain.touch_actions import object_command
from openhasp_config_manager.gui.domain.touch_groups import group_values
from openhasp_config_manager.gui.qt.widgets.pagelayout.openhasp_widgets.button import HaspButtonItem
from openhasp_config_manager.gui.qt.widgets.pagelayout.openhasp_widgets.drawing import set_font_files
from openhasp_config_manager.gui.qt.widgets.pagelayout.openhasp_widgets.editable_widget import EditableWidget
from openhasp_config_manager.gui.qt.widgets.pagelayout.openhasp_widgets.registry import ITEM_CLASSES
from openhasp_config_manager.gui.qt.widgets.pagelayout.openhasp_widgets.tabview import HaspTabviewItem
from openhasp_config_manager.openhasp_client.icons import IntegratedIcon
from openhasp_config_manager.openhasp_client.model.device import Device

LOGGER = logging.getLogger(__name__)


class PlateObjects:
    """
    A mixin of the preview (see the module): the class that uses it has `scene()` (a `PlateScene`), a `commandRequested`
    signal (str), `is_editing` (whether objects are selected and moved instead of touched), and calls `_init_plate_objects`
    in its constructor.
    """

    commandRequested: QtCore.pyqtBoundSignal

    def _init_plate_objects(self):
        self.objects: List[dict] = []
        self._image_files: Dict[str, Path] = {}
        self._is_movable: Callable[[Dict], bool] = lambda _obj: True
        self._is_selectable: Callable[[Dict], bool] = lambda _obj: True
        self._is_dimmed: Callable[[Dict], bool] = lambda _obj: False
        # the objects that are shown, the others are hidden; None: all of them (see `set_focus`)
        self._is_shown: Optional[Callable[[Dict], bool]] = None
        # what touching the objects changed in interact mode: the draft is never changed by it (see RuntimeState)
        self.runtime = RuntimeState()
        self._indev = Indev(self._touch_target)
        # all objects of the plate, for the groups that reach over pages (the objects of the page by default)
        self._group_objects: Callable[[], List[Dict]] = lambda: self.objects
        # the commands of `action`s that run after the mouse event; the timer belongs to the preview (`self` is a
        # QObject), so a preview that is gone runs none
        self._commands: List[str] = []
        self._command_timer = QtCore.QTimer(self)
        self._command_timer.setSingleShot(True)
        self._command_timer.setInterval(0)
        self._command_timer.timeout.connect(self._run_commands)

    @property
    def is_editing(self) -> bool:
        raise NotImplementedError

    # --- the device ---

    def set_image_files(self, files: Dict[str, Path]):
        """:param files: the image files of the device: their name on the plate -> the file, see `image_file`"""
        self._image_files = files

    def set_font_files(self, files: Dict[str, Path]):
        """:param files: the font files of the device (`.ttf`, and `.bin` files, which can be fonts): their name on the plate -> the file"""
        set_font_files(files)

    def image_file(self, src: str) -> Optional[Path]:
        """:return: the file the `src` of an object means, if the device has it"""
        return find_image_file(src, self._image_files)

    def set_device_files(self, device: Device):
        """The images and fonts of a device."""
        self.set_image_files({image.name: image.path for image in device.images})
        self.set_font_files(
            {font.name: font.path for font in [*device.fonts, *device.images] if font.name.endswith((".ttf", ".bin"))}
        )

    # --- which objects can be moved, selected, are dimmed or shown ---

    def set_movable_predicate(self, is_movable: Callable[[Dict], bool]):
        """Decides which objects can be dragged in edit mode (others can still be selected)."""
        self._is_movable = is_movable

    def set_selectable_predicate(self, is_selectable: Callable[[Dict], bool]):
        """Decides which objects can be selected in edit mode (e.g. in part mode only those of the part)."""
        self._is_selectable = is_selectable

    def _update_flags(self, item: EditableWidget):
        item.movable = self.is_editing and self._is_movable(item.obj_data)
        item.editable = self.is_editing and self._is_selectable(item.obj_data)

    def set_dimmed_predicate(self, is_dimmed: Callable[[Dict], bool]):
        """Which objects to dim, e.g. those that are not in the file highlighted in the file tree."""
        self._is_dimmed = is_dimmed
        for item in self.editable_items():
            item.set_dimmed(is_dimmed(item.obj_data))

    @property
    def is_focused(self) -> bool:
        """Whether only some of the objects are shown (see `set_focus`)."""
        return self._is_shown is not None

    def _apply_focus(self):
        items = self.editable_items()
        shown = {id(item) for item in items if self._is_shown is None or self._is_shown(item.obj_data)}
        # the tabview of a shown object on one of its tabs stays, or the object would be hidden with it
        for item in items:
            if id(item) in shown:
                parent = item.parentItem()
                while parent is not None:
                    shown.add(id(parent))
                    parent = parent.parentItem()
        for item in items:
            item.set_shown(id(item) in shown)

    def _focus_rect(self) -> Optional[QRectF]:
        """:return: the area of the plate the shown objects cover (see `set_focus`), None if all objects are shown or none"""
        if self._is_shown is None:
            return None
        rect = QRectF()
        for item in self.editable_items():
            if item.isVisible() and self._is_shown(item.obj_data):
                rect = rect.united(item.mapRectToScene(item.obj_rect))
        return None if rect.isEmpty() else rect

    # --- touches ---

    def set_group_objects(self, provider: Callable[[], List[Dict]]):
        """
        Where to find the objects of all pages, for objects in a group (`groupid`) that follow each other over pages, and objects that
        commands change.
        """
        self._group_objects = provider

    def run_command(self, command: str):
        """Run a command of an `action`. After the mouse event: a command can change the page, which clears the scene."""
        self._commands.append(command)
        self._command_timer.start()

    def _run_commands(self):
        commands, self._commands = self._commands, []
        for command in commands:
            self._run_command(command)

    def _run_command(self, command: str):
        """A command that sets a property of an object (`p1b2.val 1`) changes it like a touch does, on any page."""
        target = object_command(command)
        if target is not None:
            obj = next(
                (obj for obj in self._group_objects() if obj.get("page") == target.page and obj.get("id") == target.id), None
            )
            # the plate warns about an object that doesn't exist
            if obj is not None:
                key = object_key(obj)
                self.runtime.set(key, target.attribute, target.value, obj)
                for item in self.editable_items():
                    if item.key == key:
                        item.runtime_changed()
        self.commandRequested.emit(command)

    def follow_group(self, source: EditableWidget, power: bool, value: int, minimum: int, maximum: int):
        """The objects in the group of an object that changed take its value, on every page (`event_update_group`)."""
        objects = self._group_objects()
        values = group_values(objects, source.obj_data, power, value, minimum, maximum)
        by_key = {object_key(obj): obj for obj in objects}
        for key, member_value in values.items():
            self.runtime.set(key, "val", member_value, by_key[key])
        for item in self.editable_items():
            if item.key in values:
                item.runtime_changed()

    def _touch_target(self, point: Point) -> Optional[EditableWidget]:
        """:return: the object a finger at a point of the plate presses: the topmost that is clickable (`lv_indev_search_obj`)"""
        scene_point = QtCore.QPointF(*point)
        for item in self.scene().items(Qt.SortOrder.DescendingOrder):
            if isinstance(item, EditableWidget) and item.isVisible() and is_clickable(item.data):
                local = item.mapFromScene(scene_point)
                # an object on a tab is only there where the tab is (`lv_indev_search_obj` only looks inside of the parent)
                if item.isClipped() and not item.clipPath().contains(local):
                    continue
                if item.hit(local):
                    return item
        return None

    def finger(self, point: Point, now: float):
        """The finger is at a point of the plate (pressing, or moving while it presses)."""
        if not self._indev.is_pressing:
            self._close_list_unless_touched(point)
        self._indev.press(point, now)

    def _close_list_unless_touched(self, point: Point):
        """A new press somewhere else than on the open list of a dropdown closes it (the dropdown loses the focus), the value stays."""
        key = self.runtime.open_dropdown
        if key is None:
            return
        target = self._touch_target(point)
        if target is None or target.key != key:
            self.runtime.open_dropdown = None
            for item in self.editable_items():
                if item.key == key:
                    item.runtime_changed()

    # --- the items ---

    def load_objects(self):
        # the items the finger was on are gone
        self._indev.forget()
        self.runtime.pressed, self.runtime.pressed_part = None, None
        # first, in one go: clearing the scene deselects the items one by one, and the selection would report items whose
        # objects are not in the draft anymore (e.g. after removing several objects)
        self.scene().clearSelection()
        self.scene().clear()
        for obj_data in self.objects:
            obj_type = obj_data.get("obj")
            if not obj_type:
                continue  # Skip objects with no type

            item = None
            if obj_type == "btn":
                item = HaspButtonItem(obj_data=obj_data, parent_widget=self)
            elif obj_type in ITEM_CLASSES:
                item = ITEM_CLASSES[obj_type](obj_data=obj_data, parent_widget=self)

            if item is not None:
                LOGGER.debug(f"Adding '{obj_type}' item to scene: {item}")
                self._update_flags(item)
                item.set_dimmed(self._is_dimmed(item.obj_data))
                self.scene().addItem(item)
        self._nest_items()
        self._apply_focus()

    def _nest_items(self):
        """Put the items of the objects on a tab on the page of the tab in its tabview: `x`/`y` are relative to it."""
        items = {item.key: item for item in self.editable_items()}
        for item in items.values():
            tab = tab_of(self.objects, item.obj_data)
            tabview = None if tab is None else items.get((tab.get("page"), tab.get("parentid")))
            page = tabview.tab_page(tab) if isinstance(tabview, HaspTabviewItem) else None
            if item.parentItem() is not page:
                item.setParentItem(page)

    def editable_items(self) -> List[EditableWidget]:
        return [item for item in self.scene().items() if isinstance(item, EditableWidget)]

    @staticmethod
    def _replace_unicode_with_html(text: str, size: int) -> str:
        """
        Wraps icons in HTML font tags so they render with the correct MDI font
        while leaving regular text alone.
        """
        import qtawesome as qta

        processed_text = html.escape(text).replace("\n", "<br/>")

        # Get the actual font name qtawesome uses (usually 'Material Design Icons')
        mdi_font_family = qta.font("mdi6", size).family()

        for unicode_char, icon_name in IntegratedIcon.entries():
            if unicode_char in processed_text:
                icon_char = qta.charmap(f"mdi6.{icon_name}")
                # Wrap only the icon in a font tag
                replacement = f'<span style="font-family:{mdi_font_family};">{icon_char}</span>'
                processed_text = processed_text.replace(unicode_char, replacement)

        # like on the plate, spaces are not collapsed: e.g. "a   |   b" keeps its gaps
        return f'<span style="white-space:pre-wrap;">{processed_text}</span>'

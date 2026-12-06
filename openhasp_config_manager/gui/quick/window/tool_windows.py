"""
The tool windows of the Qt Quick window, like those of IntelliJ: the views around the center (the preview), with a rail of
buttons at the left, right and bottom edge (`gui/domain/tool_window_rails.py` has the model, `ToolWindowLayout`, shared
with the widget window, and the words: a place is a `Slot`). `ToolWindows` holds the arrangement for QML
(`qml/Ohcm/Window/ToolWindowArea.qml`) and does what the user does to it: open and close a view, move it, resize a place.

- `views`: a row per view (key: its name) with `title`, `icon`, `slot`, `label` (of its place), `side` (of its
  place), `open`, `floating`, `compact`, `source` (the QML of the view, "" for a placeholder) and `actions` (the buttons
  of its header, see `provide_actions`). Its rows are never replaced, so the views QML built stay (and keep their
  state) when they move, also into a window of their own and back.
- `places`: a `Place` per slot (`places.left_top`, ...) with the buttons of its group of a rail (`buttons`, a
  `KeyedListModel`), the view it shows and its size.

A view floats (`setFloating`, `floatAt` for one dragged out of the window): it shows in a window of its own
(`ToolFloatingWindow`), keeps its place, and leaves that open for another view; closing its window closes it. Where its
window is (`windowGeometry`, `setWindowGeometry`) is remembered with the arrangement.

The views of the window are `VIEWS`: the names are those of the docks of the widget window, so both read the same
remembered arrangement (`LAYOUT_KEY`) during the move. A part shows its own view with `provide(name, source)` (the URL of
a QML file whose root has `required property QtObject app`), so it needs to edit nothing here; buttons in the header of
its view with `provide_actions(name, [HeaderAction(...)])` (each runs a command of `app.commands`). The preview shows
itself in the center the same way (`provide_center(source)`, `centerSource`). Parts that work only while
their view can be seen (screenshots, logs) listen to `viewVisible(name, visible)` or ask `isVisible(name)`; the
arrangement remembers itself in `QSettings` at every change.
"""

import json
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Optional

from PyQt6.QtCore import QObject, QSettings, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication

from openhasp_config_manager.gui.domain.tool_window_rails import (
    LAYOUT_KEY,
    SHOW_RAILS_KEY,
    WINDOW_MINIMUM,
    RailClick,
    Side,
    Slot,
    ToolWindowLayout,
    click_action,
    drop_target,
    place_window,
)
from openhasp_config_manager.gui.quick.models import KeyedListModel
from openhasp_config_manager.gui.quick.window.commands import Commands
from openhasp_config_manager.gui.quick.window.menus import RESET_LAYOUT, SHOW_RAILS, TOOL_PREFIX

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ToolView:
    """A view of the window, as it starts (and after *Restore default layout*)."""

    name: str
    title: str
    icon: str
    """An mdi6 icon (`image://icon/<icon>`)."""
    slot: Slot
    """Its first place."""
    is_open: bool = False
    """Open at the first start."""
    compact: bool = False
    """It takes the height its content asks for (up to half of its side), not half, while the split wasn't changed."""


VIEWS: tuple[ToolView, ...] = (
    # in the order of the View menu (Alt+1, ...), as the widget window has them
    ToolView("devices_dock", "Devices", "devices", Slot.LEFT_TOP, is_open=True, compact=True),
    ToolView("files_dock", "Files", "file-tree-outline", Slot.LEFT_BOTTOM, is_open=True),
    ToolView("properties_dock", "Properties", "tune-vertical", Slot.RIGHT_TOP),
    ToolView("jsonl_dock", "Code", "code-braces", Slot.BOTTOM_LEFT, is_open=True),
    ToolView("page_jsonl_dock", "Page JSONL", "code-json", Slot.BOTTOM_LEFT),
    ToolView("logs_dock", "Logs", "console", Slot.BOTTOM_RIGHT),
    ToolView("live_device_dock", "Live device", "monitor-screenshot", Slot.RIGHT_BOTTOM),
)


@dataclass(frozen=True)
class HeaderAction:
    """A button in the header of a view: it runs the command `id` of `app.commands` (enabled and checked as it says)."""

    id: str
    icon: str
    """An mdi6 icon."""
    tip: str
    checked_icon: str = ""
    """The icon while the command is checked, if it has another one (an eye that is open while all files show)."""


BUTTON_TIP = "Drag to another group or rail to move it, right-click for more"
HEADER_TIP = "Drag to a rail to move it there, or out of the window into a window of its own"


class Place(QObject):
    """A place next to the center (a `Slot`): the buttons of its group of a rail, the view it shows, its size."""

    changed = pyqtSignal()

    def __init__(self, slot: Slot, parent: QObject) -> None:
        super().__init__(parent)
        self._slot = slot
        self._buttons = KeyedListModel(self)
        self._shown = ""
        self._size = (0, 0)
        self._has_size = False
        self._compact = False

    def update(
        self,
        buttons: Sequence[tuple[str, Mapping[str, Any]]],
        shown: str,
        size: tuple[int, int],
        has_size: bool,
        compact: bool,
    ) -> None:
        self._buttons.show(buttons)
        state = (shown, size, has_size, compact)
        if state != (self._shown, self._size, self._has_size, self._compact):
            self._shown, self._size, self._has_size, self._compact = state
            self.changed.emit()

    @pyqtProperty(str, constant=True)
    def slot(self) -> str:
        return self._slot.value

    @pyqtProperty(str, constant=True)
    def side(self) -> str:
        return self._slot.side.value

    @pyqtProperty(str, constant=True)
    def label(self) -> str:
        return self._slot.label

    @pyqtProperty(QObject, constant=True)
    def buttons(self) -> KeyedListModel:
        """The buttons of the views of the place, in their order: rows `{title, icon, tip, open}`, keyed by name."""
        return self._buttons

    @pyqtProperty(str, notify=changed)
    def shown(self) -> str:
        """The name of the open view of the place, "" while none is open."""
        return self._shown

    @pyqtProperty(int, notify=changed)
    def width(self) -> int:
        return self._size[0]

    @pyqtProperty(int, notify=changed)
    def height(self) -> int:
        return self._size[1]

    @pyqtProperty(bool, notify=changed)
    def hasSize(self) -> bool:
        """Whether its size is its own (the user's): the split of a side is in halves until both of its places have one."""
        return self._has_size

    @pyqtProperty(bool, notify=changed)
    def compact(self) -> bool:
        """Its open view is compact (`ToolView.compact`)."""
        return self._compact


class ToolWindows(QObject):
    """See the module."""

    viewOpened = pyqtSignal(str, bool)
    """A view opened (True) or closed (False), whichever way."""
    viewVisible = pyqtSignal(str, bool)
    """A view can be seen now (True) or not any more (False): open, and the window shows."""
    showRailsChanged = pyqtSignal()
    centerChanged = pyqtSignal()

    def __init__(self, views: Sequence[ToolView] = VIEWS, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._views = {view.name: view for view in views}
        self._sources: dict[str, str] = {}
        self._actions: dict[str, list[dict[str, str]]] = {}
        self._center = ""
        self._visible: set[str] = set()
        self.layout = ToolWindowLayout()
        self._load()
        for view in views:
            self.layout.add(view.name, view.slot, view.is_open)
        self.layout.normalize()
        self._show_rails = bool(QSettings().value(SHOW_RAILS_KEY, True, type=bool))
        self._views_model = KeyedListModel(self)
        self._places = {slot: Place(slot, self) for slot in Slot}
        self._open = set(self.layout.open)
        self._update()

    # -- for QML --------------------------------------------------------------------------------------------------

    @pyqtProperty(QObject, constant=True)
    def views(self) -> KeyedListModel:
        """A row per view (see the module)."""
        return self._views_model

    @pyqtProperty("QVariantMap", constant=True)
    def places(self) -> dict[str, QObject]:
        """The `Place` of each slot, by its value (`left_top`, ...)."""
        return {slot.value: place for slot, place in self._places.items()}

    @pyqtProperty("QVariantList", constant=True)
    def slots(self) -> list[dict[str, str]]:
        """Every place as `{slot, label}`, in the order of *Move to*."""
        return [{"slot": slot.value, "label": slot.label} for slot in Slot]

    @pyqtProperty(str, notify=centerChanged)
    def centerSource(self) -> str:
        """The QML of the center (the preview's view, `provide_center`), "" for the placeholder."""
        return self._center

    @pyqtProperty(bool, notify=showRailsChanged)
    def showRails(self) -> bool:
        return self._show_rails

    @pyqtSlot(bool)
    def setShowRails(self, shown: bool) -> None:
        if shown != self._show_rails:
            self._show_rails = shown
            QSettings().setValue(SHOW_RAILS_KEY, shown)
            self.showRailsChanged.emit()

    @pyqtSlot(str, result=bool)
    def isOpen(self, name: str) -> bool:
        return name in self.layout.open

    @pyqtSlot(str, result=bool)
    def isVisible(self, name: str) -> bool:
        return name in self._visible

    @pyqtSlot(str)
    def open(self, name: str) -> None:
        """Opens a view; the other open view of its place closes."""
        self.layout.open_view(name)
        self._changed()

    @pyqtSlot(str)
    def close(self, name: str) -> None:
        self.layout.set_open(name, False)
        self._changed()

    @pyqtSlot(str, bool)
    def setOpen(self, name: str, is_open: bool) -> None:
        if is_open:
            self.open(name)
        else:
            self.close(name)

    @pyqtSlot(str)
    def toggle(self, name: str) -> None:
        """A click on the button of a view: opens it, or closes it while it is open."""
        self.setOpen(name, click_action(self.isOpen(name)) is RailClick.SHOW)

    @pyqtSlot(str, str, int)
    def move(self, name: str, slot: str, index: int = -1) -> None:
        """Moves a view to a place (also within its place), before the button at `index` there (-1: at the end)."""
        self.layout.move(name, Slot(slot), None if index < 0 else index)
        self._changed()

    @pyqtSlot(str, float, float, "QVariantList", "QVariantList", result="QVariantMap")
    def dropTarget(self, side: str, length: float, position: float, primary: list[float], secondary: list[float]) -> dict:
        """Where a button dropped on a rail goes (`drop_target`): `{slot, index}`."""
        slot, index = drop_target(Side(side), round(length), round(position), primary, secondary)
        return {"slot": slot.value, "index": index}

    @pyqtSlot(str, bool)
    def setFloating(self, name: str, floating: bool) -> None:
        """
        Floats a view in a window of its own (it opens; its window where it was last) or docks it again in its place (as
        the open view there, if it is open).
        """
        self.layout.set_floating(name, floating)
        self._changed()

    @pyqtSlot(str, int, int, int, int)
    def floatAt(self, name: str, x: int, y: int, width: int, height: int) -> None:
        """Floats a view in a window at this place of the desktop: one dragged out of the main window, let go there."""
        self.layout.windows[name] = (x, y, width, height)
        self.setFloating(name, True)

    @pyqtSlot(str, int, int, int, int)
    def floatFrom(self, name: str, x: int, y: int, width: int, height: int) -> None:
        """Floats a view where its window was last, else at this place of the desktop (where the docked view was)."""
        self.layout.windows.setdefault(name, (x, y, width, height))
        self.setFloating(name, True)

    @pyqtSlot(str, result=bool)
    def isFloating(self, name: str) -> bool:
        return self.layout.is_floating(name)

    @pyqtSlot(str, result="QVariantMap")
    def windowGeometry(self, name: str) -> dict[str, int]:
        """
        Where the window of a floating view shows (`place_window`): `{x, y, width, height}`, where it was if that is on a
        screen still.
        """
        screens = []
        for screen in QGuiApplication.screens():
            room = screen.availableGeometry()
            screens.append((room.x(), room.y(), room.width(), room.height()))
        primary = QGuiApplication.primaryScreen()
        if primary is not None:
            # the main screen first: a window that is nowhere goes there
            room = primary.availableGeometry()
            screens.insert(0, (room.x(), room.y(), room.width(), room.height()))
        x, y, width, height = place_window(self.layout.windows.get(name), screens)
        return {"x": x, "y": y, "width": width, "height": height}

    @pyqtSlot(str, int, int, int, int)
    def setWindowGeometry(self, name: str, x: int, y: int, width: int, height: int) -> None:
        """The window of a floating view moved or changed its size: it shows there next time (also after a restart)."""
        if width > 0 and height > 0 and self.layout.windows.get(name) != (x, y, width, height):
            self.layout.windows[name] = (x, y, width, height)
            self._save()

    @pyqtProperty(int, constant=True)
    def windowMinimumWidth(self) -> int:
        return WINDOW_MINIMUM[0]

    @pyqtProperty(int, constant=True)
    def windowMinimumHeight(self) -> int:
        return WINDOW_MINIMUM[1]

    @pyqtProperty(str, constant=True)
    def headerTip(self) -> str:
        """The tooltip of the title of a docked view: it can be dragged."""
        return HEADER_TIP

    @pyqtSlot("QVariantMap")
    def setSizes(self, sizes: Mapping[str, Sequence[float]]) -> None:
        """
        The sizes of the places that show a view, as `[width, height]`, after a handle was let go: they keep them when
        the views move and the app starts again.
        """
        for slot, (width, height) in sizes.items():
            if width > 0 and height > 0:
                self.layout.sizes[Slot(slot)] = (round(width), round(height))
        self._changed()

    @pyqtSlot()
    def restoreDefaultLayout(self) -> None:
        """Every view back to its first place, open if it was at first, in the first sizes."""
        self.layout.reset()
        self._changed()

    @pyqtSlot(str, bool)
    def setVisible(self, name: str, visible: bool) -> None:
        """What QML reports: whether a view can be seen (see `viewVisible`)."""
        if visible == (name in self._visible):
            return
        if visible:
            self._visible.add(name)
        else:
            self._visible.discard(name)
        self.viewVisible.emit(name, visible)

    # -- for Python -----------------------------------------------------------------------------------------------

    def restore_default_layout(self) -> None:
        self.restoreDefaultLayout()

    def provide(self, name: str, source: QUrl | str) -> None:
        """
        The QML of a view (a file of the module of its part), instead of the placeholder: its root gets the `app`
        (`required property QtObject app`) and fills the view below its header. Best before the window loads; later, it
        takes the place of the placeholder (also one that shows).
        """
        if name not in self._views:
            raise KeyError(f"no view {name!r}")
        self._sources[name] = source.toString() if isinstance(source, QUrl) else source
        self._update()

    def provide_actions(self, name: str, actions: Sequence[HeaderAction]) -> None:
        """The buttons in the header of a view (before its *Move to*), replacing those it had."""
        if name not in self._views:
            raise KeyError(f"no view {name!r}")
        self._actions[name] = [
            {"id": action.id, "icon": action.icon, "checkedIcon": action.checked_icon or action.icon, "tip": action.tip}
            for action in actions
        ]
        self._update()

    def provide_center(self, source: QUrl | str) -> None:
        """The QML of the center (the preview's), like `provide` (its root gets the `app`)."""
        self._center = source.toString() if isinstance(source, QUrl) else source
        self.centerChanged.emit()

    @property
    def names(self) -> list[str]:
        return list(self._views)

    def menu_views(self) -> list[tuple[str, str]]:
        """The views for the View menu: name and title."""
        return [(view.name, view.title) for view in self._views.values()]

    def register_commands(self, commands: Commands) -> None:
        """The entries of the View menu (`menus.tool_window_entries`): a view each, the rails, the default layout."""
        for name in self._views:
            commands.add(TOOL_PREFIX + name, lambda name=name: self.toggle(name), checked=lambda name=name: self.isOpen(name))
        commands.add(SHOW_RAILS, lambda: self.setShowRails(not self._show_rails), checked=lambda: self._show_rails)
        commands.add(RESET_LAYOUT, self.restore_default_layout)
        commands.refresh_on(self.viewOpened)
        commands.refresh_on(self.showRailsChanged)

    # -- inside ---------------------------------------------------------------------------------------------------

    def _changed(self) -> None:
        self._update()
        self._save()
        opened = self.layout.open - self._open
        closed = self._open - self.layout.open
        self._open = set(self.layout.open)
        # those that closed first: a part that follows a place sees it empty, then the new view
        for name in sorted(closed, key=self.names.index):
            self.viewOpened.emit(name, False)
        for name in sorted(opened, key=self.names.index):
            self.viewOpened.emit(name, True)

    def _update(self) -> None:
        layout = self.layout
        self._views_model.show(
            [
                (
                    name,
                    {
                        "title": view.title,
                        "icon": view.icon,
                        "slot": layout.slot_of(name).value,
                        "label": layout.slot_of(name).label,
                        "side": layout.slot_of(name).side.value,
                        "open": name in layout.open,
                        "floating": layout.is_floating(name),
                        "compact": view.compact,
                        "source": self._sources.get(name, ""),
                        "actions": self._actions.get(name, []),
                    },
                )
                for name, view in self._views.items()
            ]
        )
        for slot, place in self._places.items():
            shown = layout.shown(slot) or ""
            place.update(
                [
                    (
                        name,
                        {
                            "title": self._views[name].title,
                            "icon": self._views[name].icon,
                            "tip": f"{self._views[name].title}\n{BUTTON_TIP}",
                            "open": name in layout.open,
                        },
                    )
                    for name in layout.views(slot)
                ],
                shown,
                layout.size(slot),
                layout.has_size(slot),
                shown != "" and self._views[shown].compact,
            )

    def _load(self) -> None:
        stored = QSettings().value(LAYOUT_KEY, None)
        if stored is None:
            return
        try:
            value = json.loads(stored)
        except (TypeError, ValueError):
            value = None
        if value is None or not self.layout.load(value):
            log.warning("Ignoring the remembered arrangement of the panels: it can't be read")

    def _save(self) -> None:
        QSettings().setValue(LAYOUT_KEY, json.dumps(self.layout.to_json()))

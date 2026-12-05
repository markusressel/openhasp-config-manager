"""
Spike 3: the backend of the tool windows in Qt Quick. It wraps `ToolWindowLayout` (gui/domain/tool_window_rails.py), the
model the widget rails use, and exposes it to QML as one complete dict (`state`) plus slots for what the user does.
QML only shows and moves: what a click, a drop or a menu entry does is decided here, or in the model.
"""

import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PyQt6.QtCore import QObject, QSettings, pyqtProperty, pyqtSignal, pyqtSlot

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from openhasp_config_manager.gui.domain.tool_window_rails import (  # noqa: E402
    RailClick,
    Side,
    Slot,
    ToolWindowLayout,
    click_action,
    drop_target,
)

# A copy of `DEFAULT_SIZES` of gui/qt/window/tool_window_rails.py: importing that module would pull in the widgets. In the
# real thing it belongs to the domain module, next to the model.
DEFAULT_SIZES = {Side.LEFT: 280, Side.RIGHT: 360, Side.BOTTOM: 280}
SETTINGS_KEY = "spike/tool_windows"

VIEWS: List[Tuple[str, str, Slot, bool]] = [
    # name, title, first place, open at first
    ("devices", "Devices", Slot.LEFT_TOP, True),
    ("files", "Files", Slot.LEFT_BOTTOM, True),
    ("properties", "Properties", Slot.RIGHT_TOP, True),
    ("live_device", "Live device", Slot.RIGHT_BOTTOM, False),
    ("code", "Code", Slot.BOTTOM_LEFT, True),
    ("logs", "Logs", Slot.BOTTOM_RIGHT, False),
]


class ToolWindows(QObject):
    """The arrangement of the views for QML: `state` holds everything it shows, `changed` tells it changed."""

    changed = pyqtSignal()

    def __init__(self, views=VIEWS, settings_key: Optional[str] = SETTINGS_KEY, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._settings_key = settings_key
        self._titles: Dict[str, str] = {}
        self.layout = ToolWindowLayout()
        if settings_key is not None:
            stored = QSettings().value(settings_key, None)
            if stored:
                self.layout.load(json.loads(stored))
        for name, title, slot, is_open in views:
            self._titles[name] = title
            self.layout.add(name, slot, is_open)
        self.layout.normalize()
        self._state = self._build_state()

    # --- what QML shows ---

    def _size(self, slot: Slot) -> List[int]:
        remembered = self.layout.sizes.get(slot)
        if remembered is not None:
            return list(remembered)
        default = DEFAULT_SIZES[slot.side]
        return [default, default]

    def _build_state(self) -> Dict:
        """Complete: every slot, view and side has its key, so QML needs no guards."""
        layout = self.layout
        return {
            "names": layout.names,
            "titles": dict(self._titles),
            "slots": {slot.value: layout.views(slot) for slot in Slot},
            "open": {name: name in layout.open for name in layout.names},
            "slotOf": {name: layout.slot_of(name).value for name in layout.names},
            "shown": {slot.value: layout.shown(slot) or "" for slot in Slot},
            "sizes": {slot.value: self._size(slot) for slot in Slot},
            # whether a remembered size of the place exists: the split of a side is in halves until both have one
            "sized": {slot.value: slot in layout.sizes for slot in Slot},
            "labels": {slot.value: slot.label for slot in Slot},
        }

    @pyqtProperty("QVariantMap", notify=changed)
    def state(self) -> Dict:
        return self._state

    def _changed(self):
        self._state = self._build_state()
        self.changed.emit()
        self.save()

    # --- what the user does ---

    @pyqtSlot(str)
    def toggle(self, name: str):
        """A click on the button of a view: open it (closing the other one of its place) or close it."""
        self.setOpen(name, click_action(name in self.layout.open) is RailClick.SHOW)

    @pyqtSlot(str, bool)
    def setOpen(self, name: str, is_open: bool):
        if is_open:
            # the model leaves this to the caller (the widgets close the other dock, whose signal updates the model)
            for other in self.layout.others_open(name):
                self.layout.set_open(other, False)
        self.layout.set_open(name, is_open)
        self._changed()

    @pyqtSlot(str, str, int)
    def move(self, name: str, slot: str, index: int = -1):
        """Move a view to a place, before the button at `index` there (-1: at the end)."""
        self.layout.move(name, Slot(slot), None if index < 0 else index)
        self._changed()

    @pyqtSlot(str, float, float, "QVariantList", "QVariantList", result="QVariantMap")
    def dropTarget(self, side: str, length: float, position: float, primary: List[float], secondary: List[float]) -> Dict:
        """Where a button dropped on a rail goes (`drop_target`): the place and the index among its buttons."""
        slot, index = drop_target(Side(side), int(length), int(position), primary, secondary)
        return {"slot": slot.value, "index": index}

    @pyqtSlot("QVariantMap")
    def setSizes(self, sizes: Dict[str, List[float]]):
        """The sizes of the places that show a view, as (width, height), after a handle was let go."""
        for slot, (width, height) in sizes.items():
            if width > 0 and height > 0:
                self.layout.sizes[Slot(slot)] = (round(width), round(height))
        self._changed()

    @pyqtSlot()
    def reset(self):
        self.layout.reset()
        self._changed()

    def save(self):
        if self._settings_key is not None:
            QSettings().setValue(self._settings_key, json.dumps(self.layout.to_json()))

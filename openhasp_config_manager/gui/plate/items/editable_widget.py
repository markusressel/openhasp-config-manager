from typing import Dict, List, Mapping, Optional

from PyQt6 import QtGui, QtCore
from PyQt6.QtWidgets import QGraphicsObject

from openhasp_config_manager.gui.domain.draft.page_objects import is_hidden
from openhasp_config_manager.gui.domain.interaction import Key, Point, RuntimeState, is_true, object_key
from openhasp_config_manager.gui.domain.problems import geometry_value
from openhasp_config_manager.gui.domain.touch_actions import action_commands
from openhasp_config_manager.gui.domain.style_parts import Part, State, style_key

# the opacity of objects that are hidden on the plate
HIDDEN_OPACITY = 0.3
# the opacity of objects that are not highlighted, while the objects of a file are (on top of HIDDEN_OPACITY)
DIMMED_OPACITY = 0.25
# the space around an object that is part of its bounding rect, for the pen width of the selection outline (prevents smearing)
SELECTION_MARGIN = 3


# the states whose style properties apply in a state, in the order of precedence (like LVGL: the most specific state wins)
_STATE_FALLBACK: Dict[State, List[State]] = {
    State.DEFAULT: [State.DEFAULT],
    State.TOGGLED: [State.TOGGLED, State.DEFAULT],
    State.PRESSED: [State.PRESSED, State.DEFAULT],
    State.PRESSED_TOGGLED: [State.PRESSED_TOGGLED, State.PRESSED, State.TOGGLED, State.DEFAULT],
    State.DISABLED: [State.DISABLED, State.DEFAULT],
    State.DISABLED_TOGGLED: [State.DISABLED_TOGGLED, State.DISABLED, State.TOGGLED, State.DEFAULT],
}


def state_fallback(state: State) -> List[State]:
    """:return: the states whose style properties apply in a state, the most specific first"""
    return _STATE_FALLBACK[state]


class EditableWidget(QGraphicsObject):
    @property
    def obj_data(self):
        return self._object_data

    @property
    def obj_id(self):
        return self.obj_data.get("id", 0)

    @property
    def obj_x(self) -> int:
        return geometry_value(self.obj_data, "x")

    @property
    def obj_y(self) -> int:
        return geometry_value(self.obj_data, "y")

    @property
    def obj_w(self) -> int:
        return geometry_value(self.obj_data, "w")

    @property
    def obj_h(self) -> int:
        return geometry_value(self.obj_data, "h")

    @property
    def key(self) -> Key:
        return object_key(self.obj_data)

    @property
    def data(self) -> Mapping:
        """
        The properties of the object as they are on the plate after touching it (`val` after a toggle, ...): the draft's properties with
        what the touches changed on top. Draw from this, never write to it: the draft is only changed through the session.
        """
        return self.runtime.effective(self.key, self.obj_data)

    @property
    def is_toggled(self) -> bool:
        """Whether the object is checked: a switch or checkbox that is on, a button that toggles and is on."""
        data = self.data
        obj = data.get("obj")
        if obj in ("switch", "checkbox"):
            return is_true(data.get("val"), False)
        return obj == "btn" and is_true(data.get("toggle"), False) and is_true(data.get("val"), False)

    @property
    def is_enabled(self) -> bool:
        return is_true(self.obj_data.get("enabled"), True)

    @property
    def is_pressed(self) -> bool:
        """Whether a finger is pressing the object as a whole (not one of its buttons or rows, see `RuntimeState.pressed_part`)."""
        return self.runtime.is_pressed(self.key) and self.runtime.pressed_part is None

    @property
    def state(self) -> State:
        """The state the plate draws the object in: the style properties of this state (and the ones it falls back to) apply."""
        toggled = self.is_toggled
        if not self.is_enabled:
            return State.DISABLED_TOGGLED if toggled else State.DISABLED
        if self.is_pressed:
            return State.PRESSED_TOGGLED if toggled else State.PRESSED
        return State.TOGGLED if toggled else State.DEFAULT

    def own_style(self, name: str, part: Part, state: State):
        """:return: the value of a style property of the object for exactly this part and state, None if it has none"""
        data = self.obj_data
        if part == Part.MAIN and state == State.DEFAULT and name in data:
            return data[name]
        return data.get(style_key(name, part, state))

    def style(self, name: str, default=None, part: Part = Part.MAIN, state: Optional[State] = None):
        """
        :param name: a style property without suffix, e.g. `bg_color`
        :param part: the part of the object the style is for: the key is `<name><part><state>`, e.g. `bg_color20` is the color of
            the knob (`Part.KNOB`) in the default state. `radius` and `radius00` are the same, see `style_parts.py`.
        :param state: the state to look up, the state of the object (`state`) by default. The properties of the states it falls back to
            apply as well, e.g. `bg_color` for a disabled object without `bg_color04`.
        :return: the value of the property for a part and state, `default` if the object has none
        """
        for candidate in state_fallback(self.state if state is None else state):
            found = self.own_style(name, part, candidate)
            if found is not None:
                return found
        return default

    def __init__(self, obj_data: Dict, parent_widget=None):
        """
        :param obj_data: the rendered object (it belongs to the draft, see PlateSession)
        :param parent_widget: the plate the item is drawn on (`PlateHost`), for icons and the other objects of the page
        """
        self._object_data = obj_data
        self._dimmed = False
        # False while the preview shows only some other objects (see `PlateHost.set_focus`)
        self._shown = True
        self.parent_widget = parent_widget
        # what touching the objects changed, shared by the objects of the preview (a lone object has its own)
        self.runtime: RuntimeState = parent_widget.runtime if parent_widget is not None else RuntimeState()
        super().__init__()

        # Initial sync: Move the item to the position defined in the JSON data
        self.setPos(float(self.obj_x), float(self.obj_y))
        self._update_hidden()

    def refresh(self):
        """
        Redraw the object after its data changed (the data belongs to the draft, see PlateSession).
        """
        # the bounding rect depends on w and h
        self.prepareGeometryChange()
        self.setPos(float(self.obj_x), float(self.obj_y))
        self._update_hidden()
        self._on_data_changed()
        self.update()

    def runtime_changed(self):
        """The touches changed how the object looks (the runtime state, not the draft): draw it again."""
        self.prepareGeometryChange()
        self._update_hidden()
        self.update()

    def set_dimmed(self, dimmed: bool):
        """Dim the object, e.g. while the objects of another file are highlighted."""
        self._dimmed = dimmed
        self._update_hidden()

    def set_shown(self, shown: bool):
        """Show the object, or leave it out of the preview (e.g. while only the objects of a part are shown)."""
        self._shown = shown
        self._update_hidden()

    def _update_hidden(self):
        # hidden objects stay selectable and editable, but are dimmed
        opacity = HIDDEN_OPACITY if is_hidden(self.obj_data) else 1.0
        self.setOpacity(opacity * (DIMMED_OPACITY if self._dimmed else 1.0))
        # an object that was closed by touching it (a message box) is gone, not dimmed
        self.setVisible(self._shown and not self.runtime.is_closed(self.key))

    def _on_data_changed(self):
        """
        Called after a property changed. Subclasses that derive child items or state from the data
        (text items, images, values) update them here.
        """

    def boundingRect(self) -> QtCore.QRectF:
        return self.obj_rect.adjusted(-SELECTION_MARGIN, -SELECTION_MARGIN, SELECTION_MARGIN, SELECTION_MARGIN)

    @property
    def obj_rect(self):
        return QtCore.QRectF(0, 0, self.obj_w, self.obj_h)

    def object_shape(self) -> QtGui.QPainterPath:
        """:return: the shape of the object itself, without what reaches over its edge (for `shape()`: where it is hit)"""
        path = QtGui.QPainterPath()
        path.addRect(self.obj_rect)
        return path

    def paint(self, painter, option, widget=None):
        """
        Painting is done by the specific item types (e.g., button, bar), which call this at the end. The selection is not
        the item's: the view draws it (`PlateView`).
        """

    # --- touches: the item is a `Target` of the input device (`Indev`), in interact mode ---

    def hit(self, local: QtCore.QPointF) -> bool:
        """:return: whether a point (in the coordinates of the object) touches it"""
        return self.obj_rect.contains(local)

    @property
    def keeps_press(self) -> bool:
        """Whether a finger that leaves the object still presses it (`LV_PROTECT_PRESS_LOST`: switch, slider, ...)."""
        return False

    def set_pressed(self, pressed: bool, part: Optional[int] = None):
        """Show the object (or one of its buttons, `part`) as pressed, or not anymore."""
        if pressed:
            self.runtime.pressed, self.runtime.pressed_part = self.key, part
        elif self.runtime.is_pressed(self.key):
            self.runtime.pressed, self.runtime.pressed_part = None, None
        self.runtime_changed()

    def on_press(self, point: Point):
        self.set_pressed(True)
        self._touch_event("down")

    def on_pressing(self, point: Point):
        pass

    def on_release(self, point: Point, short_click: bool):
        self.set_pressed(False)
        # a short click is the `up` event, the release after a long press the `release` event
        self._touch_event("up" if short_click else "release")

    def on_press_lost(self):
        # no event: the plate sends none for a lost press either
        self.set_pressed(False)

    def on_time(self, now: float):
        pass

    def on_long_press(self):
        self._touch_event("long")

    def on_long_press_repeat(self):
        self._touch_event("hold")

    def follow_group(self, option: int, count: int):
        """A selector (dropdown, roller, tabview) changed: the objects in its group follow (`selector_event_handler`, only if it has options)."""
        if self.parent_widget is not None and count > 1:
            self.parent_widget.follow_group(self, power=bool(option), value=option, minimum=0, maximum=count - 1)

    def toggle(self):
        """
        What happens when an object that switches (a toggle button, a switch, a checkbox) is released: it switches, and the
        objects of its group follow (`toggle_event_handler`). Such an object has no action.
        """
        checked = not self.is_toggled
        self.runtime.set(self.key, "val", int(checked), self.obj_data)
        self.runtime_changed()
        if self.parent_widget is not None:
            self.parent_widget.follow_group(self, power=checked, value=int(checked), minimum=0, maximum=1)

    def _touch_event(self, event: str):
        """
        What the generic event handler of the firmware (`generic_event_handler`) does: run the `action` for the event, and
        let the objects of the group follow (on while pressed, off after it).
        """
        if self.parent_widget is None:
            return
        for command in action_commands(self.data.get("action"), event):
            self.parent_widget.run_command(command)
        if event in ("down", "up", "release"):
            self.parent_widget.follow_group(self, power=event == "down", value=int(event == "down"), minimum=0, maximum=1)

"""
The preview of one tab: the plate of its editor (`PlateHost`), zoomed and placed in the view (`ViewTransform`, fitted to
the view or zoomed by the user), and what the mouse and keys do on it. One per tab (`PreviewBackend`), so zoom, fit and
what touching the objects changed (`RuntimeState`) stay with the tab; `PlateCanvas` paints the active one.

- **Edit mode**: a click selects the object under the mouse (Ctrl+click adds or removes it), a drag moves the selected
  objects (one object snaps to the grid and the other objects, unless Alt is held), a drag beside them selects the
  objects it touches (a rubber band). Objects whose position is a template can't be moved: a drag explains why, and the
  draft is never changed by it (`ObjectActions.report_locked`); included objects can't be selected (`is_selectable`).
  The arrows nudge the selected objects (Shift: by 10).
- **Interact mode**: the mouse is a finger on the plate (`PlateHost.touch`), a click shows a ripple.
- Everywhere: PgUp/PgDown go through the pages, Ctrl+wheel zooms at the mouse, the wheel scrolls a zoomed plate.

The view coordinates are those of the canvas (`PlateCanvas`), in pixels of the window.
"""

import time
from typing import Dict, List, Optional, Tuple

from PyQt6.QtCore import QLineF, QObject, QPointF, QRectF, Qt, QTimer, pyqtProperty, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QGuiApplication, QImage, QPainter, QPainterPath, QPen

from openhasp_config_manager.gui.domain.preview_zoom import (
    ZOOM_STEP,
    Viewport,
    ViewTransform,
    clamp_offset,
    fit_plate,
    fit_rect,
    slider_position,
    slider_zoom,
    zoom_at,
)
from openhasp_config_manager.gui.domain.ripple import Ripple, active_ripples
from openhasp_config_manager.gui.domain.snapping import Rect, snap_rect
from openhasp_config_manager.gui.qt.widgets.pagelayout.openhasp_widgets.editable_widget import EditableWidget
from openhasp_config_manager.gui.qt.widgets.pagelayout.plate_scene import ALIGNMENT_THRESHOLD, GRID_SIZE
from openhasp_config_manager.gui.quick.preview.plate import PlateHost
from openhasp_config_manager.gui.quick.shared.editor_state import RELOAD, EditorState

# how long a message next to an object stays (see `show_message`)
MESSAGE_DURATION_MS = 6000
NUDGE_STEP = 1
NUDGE_STEP_LARGE = 10
# the stripes over the parts of objects that are outside of the screen
OUTSIDE_COLOR = "#E53935"
# the opacity of black over the plate at the lowest brightness (and while the screen is off), 0..255
MAX_DARKNESS = 215
# the points of the grid are drawn only if they are at least this far apart on the screen
MIN_GRID_SPACING = 4
# the wheel scrolls a zoomed plate by this many pixels per step (120 eighths of a degree)
WHEEL_SCROLL = 60

_ARROWS = {
    Qt.Key.Key_Left.value: (-1, 0),
    Qt.Key.Key_Right.value: (1, 0),
    Qt.Key.Key_Up.value: (0, -1),
    Qt.Key.Key_Down.value: (0, 1),
}

_NO_MESSAGE = {"shown": False, "text": "", "x": 0, "top": 0, "bottom": 0}


class _Drag:
    """A press of the left button in Edit mode, until it is let go."""

    def __init__(self, start: QPointF, view_start: QPointF):
        # where it pressed, on the plate and in the view
        self.start = start
        self.view_start = view_start
        # the items that move with it, and where each was (in the coordinates of its parent)
        self.items: List[Tuple[EditableWidget, QPointF]] = []
        # an object that can't be moved (its position is a template, or it is included) under the mouse
        self.locked: Optional[EditableWidget] = None
        # the object pressed while it was selected already: without a move it becomes the only selected one
        self.narrow_to: Optional[Dict] = None
        # a drag beside the objects: the band from `start`, and the selection it adds to (Ctrl)
        self.band: Optional[QRectF] = None
        self.band_base: List[Dict] = []
        self.rubber = False
        self.moving = False


class PlateView(QObject):
    """See the module."""

    # something needs painting again
    changed = pyqtSignal()
    zoomChanged = pyqtSignal()
    fitsChanged = pyqtSignal()
    messageChanged = pyqtSignal()
    cursorChanged = pyqtSignal()
    # where the plate is in the view (the "Add object" button of an empty page sits on it)
    plateRectChanged = pyqtSignal()

    def __init__(self, editor: EditorState, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.editor = editor
        self.host = PlateHost(self)
        self.host.changed.connect(self.changed)
        self.host.commandRequested.connect(self._on_command)
        self.host.set_group_objects(self._all_objects)
        self.host.set_movable_predicate(lambda obj: editor.is_movable(obj))
        self.host.set_selectable_predicate(lambda obj: editor.is_selectable(obj))
        self.transform = ViewTransform()
        self._viewport = Viewport(0, 0)
        self._fits = True
        # how much of the plate is darkened to simulate a lower backlight, 0..255
        self.darkness = 0
        self._drag: Optional[_Drag] = None
        self._guides: Tuple[Tuple[float, ...], Tuple[float, ...]] = ((), ())
        self._hover: Optional[QPointF] = None
        self._cursor = Qt.CursorShape.ArrowCursor
        self._message = dict(_NO_MESSAGE)
        self._message_timer = QTimer(self)
        self._message_timer.setSingleShot(True)
        self._message_timer.timeout.connect(self.hide_message)
        # dimming and focus follow the editor once its signals of a change are through (see `_on_dimming_changed`)
        self._restyle_timer = QTimer(self)
        self._restyle_timer.setSingleShot(True)
        self._restyle_timer.setInterval(0)
        self._restyle_timer.timeout.connect(self._restyle)
        # click feedback in Interact mode, painted on top of the plate
        self._ripples: List[Ripple] = []
        self._ripple_timer = QTimer(self)
        self._ripple_timer.setInterval(16)
        self._ripple_timer.timeout.connect(self._on_ripple_tick)
        # the colors the canvas paints with last (for images of the plate, see `render`)
        self.selection_color = QColor("#ff4fd8")

        for signal, slot in (
            (editor.objectsChanged, self._on_objects_changed),
            (editor.selectionChanged, self.changed),
            (editor.modeChanged, self._on_mode_changed),
            (editor.snapChanged, self.changed),
            (editor.dimmingChanged, self._on_dimming_changed),
            (editor.partChanged, self._on_dimming_changed),
            (editor.fitRequested, self.fit),
            (editor.messageRequested, self._on_message_requested),
            (editor.pageChanged, self.changed),
        ):
            signal.connect(slot)
        self.host.set_editing(editor.edit_mode)
        self._on_objects_changed(RELOAD)

    def stop(self):
        """The tab closed: the editor is gone with it."""
        for timer in (self._message_timer, self._ripple_timer, self._restyle_timer, self.host._touch_timer):
            timer.stop()
        for signal, slot in (
            (self.editor.objectsChanged, self._on_objects_changed),
            (self.editor.selectionChanged, self.changed),
            (self.editor.modeChanged, self._on_mode_changed),
            (self.editor.snapChanged, self.changed),
            (self.editor.dimmingChanged, self._on_dimming_changed),
            (self.editor.partChanged, self._on_dimming_changed),
            (self.editor.fitRequested, self.fit),
            (self.editor.messageRequested, self._on_message_requested),
            (self.editor.pageChanged, self.changed),
        ):
            try:
                signal.disconnect(slot)
            except TypeError:
                pass

    # --- QML ---

    @pyqtProperty(float, notify=zoomChanged)
    def zoom(self) -> float:
        return self.transform.zoom

    @pyqtProperty(int, notify=zoomChanged)
    def zoomSlider(self) -> int:
        """The position of the zoom slider (0..100, logarithmic)."""
        return slider_position(self.transform.zoom)

    @pyqtProperty(str, notify=zoomChanged)
    def zoomText(self) -> str:
        return f"{round(self.transform.zoom * 100)} %"

    @pyqtProperty(bool, notify=fitsChanged)
    def fits(self) -> bool:
        """The plate follows the size of the view (*Fit to window*); zooming turns it off."""
        return self._fits

    @pyqtProperty("QVariantMap", notify=messageChanged)
    def message(self) -> Dict:
        """A message next to an object: its text, and where the object is in the view (x, top, bottom)."""
        return dict(self._message)

    @pyqtProperty(int, notify=cursorChanged)
    def cursor(self) -> int:
        return int(self._cursor.value)

    @pyqtProperty(QRectF, notify=plateRectChanged)
    def plateRect(self) -> QRectF:
        """The plate in the view."""
        return QRectF(*self.transform.rect_to_view(self._plate_rect()))

    # --- the editor ---

    def _all_objects(self) -> List[Dict]:
        session = self.editor.session
        return [] if session is None else [obj for objects in session.working_objects.values() for obj in objects]

    def _on_objects_changed(self, how: str):
        editor = self.editor
        if how == RELOAD:
            self._drag = None
            if editor.device is not None:
                self.host.set_device(editor.device)
            self.host.set_objects(list(editor.page_objects))
            self._restyle()
            self.plateRectChanged.emit()
        else:
            self.host.refresh_items()
            self._restyle()
        self.hide_message()
        self.changed.emit()

    def _on_mode_changed(self):
        self._drag = None
        self._set_cursor(Qt.CursorShape.ArrowCursor)
        self.host.set_editing(self.editor.edit_mode)

    def _on_dimming_changed(self):
        # The editor reports this also in the middle of a change, before its page is built again (a part tab whose
        # instance is gone asks the draft about objects it doesn't have anymore): restyle once the change is through.
        self._restyle_timer.start()

    def _restyle(self):
        """Dim and hide the objects as the editor says (part mode, the highlighted file) and update which can be dragged."""
        self._restyle_timer.stop()
        self.host.set_dimmed_predicate(self.editor.is_dimmed)
        self.host.refresh_flags()
        self._apply_focus()
        if self._fits:
            # e.g. the objects of an instance of a part, or the page around them
            self.fit()
        self.changed.emit()

    def _apply_focus(self):
        editor = self.editor
        focused = editor.session is not None and editor.part_mode is not None and not editor.show_page
        self.host.set_focus(editor.is_shown if focused else None)

    def _on_command(self, command: str):
        """A touch on an object ran a command of its `action`: the preview changed objects itself, the page changes here."""
        if self.editor.session is not None:
            self.editor.run_page_command(command)

    def _on_message_requested(self, uid: int, text: str):
        session = self.editor.session
        obj = next((obj for obj in self.editor.page_objects if session.object_uid(obj) == uid), None)
        item = None if obj is None else self.host.item_of(obj)
        if item is not None:
            self.show_message(text, item)

    # --- the plate in the view ---

    def _plate_rect(self) -> Tuple[float, float, float, float]:
        plate = self.host.plate
        return plate.x(), plate.y(), plate.width(), plate.height()

    def set_viewport(self, width: float, height: float, top: float, bottom: float):
        """The size of the canvas, and the rows of the floating bars at its top and bottom."""
        viewport = Viewport(width, height, top, bottom)
        if viewport == self._viewport:
            return
        self._viewport = viewport
        if self._fits:
            self.fit()
        else:
            self._set_transform(clamp_offset(self.transform, *self._plate_rect()[2:], viewport))

    def _set_transform(self, transform: ViewTransform):
        if transform != self.transform:
            zoomed = transform.zoom != self.transform.zoom
            self.transform = transform
            if zoomed:
                self.zoomChanged.emit()
            self.plateRectChanged.emit()
            self.hide_message()
            self.changed.emit()

    def _set_fits(self, fits: bool):
        if fits != self._fits:
            self._fits = fits
            self.fitsChanged.emit()

    def fit(self):
        """Scale the plate to fill the view between the rows of the bars, and keep it so; in part mode the shown objects."""
        self._set_fits(True)
        if self._viewport.width <= 0 or self._viewport.height <= 0:
            return
        focus = self.host.focus_rect()
        if focus is not None:
            self._set_transform(fit_rect((focus.x(), focus.y(), focus.width(), focus.height()), self._viewport))
        else:
            plate = self.host.plate
            self._set_transform(fit_plate(plate.width(), plate.height(), self._viewport))

    def set_fits(self, fits: bool):
        if fits:
            self.fit()
        else:
            self._set_fits(False)

    def _center(self) -> Tuple[float, float]:
        viewport = self._viewport
        return viewport.width / 2, viewport.top + viewport.available / 2

    def set_zoom(self, zoom: float, anchor: Optional[Tuple[float, float]] = None):
        """Zoom around a point of the view (its middle by default); fitting to the view ends."""
        self._set_fits(False)
        transform = zoom_at(self.transform, zoom, anchor or self._center())
        self._set_transform(clamp_offset(transform, *self._plate_rect()[2:], self._viewport))

    def zoom_in(self, anchor: Optional[Tuple[float, float]] = None):
        self.set_zoom(self.transform.zoom * ZOOM_STEP, anchor)

    def zoom_out(self, anchor: Optional[Tuple[float, float]] = None):
        self.set_zoom(self.transform.zoom / ZOOM_STEP, anchor)

    def set_zoom_slider(self, position: float):
        self.set_zoom(slider_zoom(position))

    def scroll(self, dx: float, dy: float):
        """Move the plate in the view (a zoomed one, as far as it reaches)."""
        transform = ViewTransform(
            self.transform.zoom, round(self.transform.offset_x + dx), round(self.transform.offset_y + dy)
        )
        self._set_transform(clamp_offset(transform, *self._plate_rect()[2:], self._viewport))

    def to_plate(self, x: float, y: float) -> QPointF:
        return QPointF(*self.transform.to_plate(x, y))

    def cursor_plate_position(self) -> Optional[Tuple[int, int]]:
        """
        :return: the point of the plate under the mouse (on the grid while snapping is on), None if the mouse isn't over the
            plate
        """
        if self._hover is None or not self.host.plate.contains(self._hover):
            return None
        point = self._hover
        if self.editor.snap:
            return round(point.x() / GRID_SIZE) * GRID_SIZE, round(point.y() / GRID_SIZE) * GRID_SIZE
        return int(point.x()), int(point.y())

    def set_screen(self, brightness: int, on: bool):
        """Darken the plate like the backlight does. :param brightness: 1..100"""
        darkness = round(MAX_DARKNESS * (100 - brightness) / 100) if on else MAX_DARKNESS
        if darkness != self.darkness:
            self.darkness = darkness
            self.changed.emit()

    # --- messages ---

    def show_message(self, text: str, item: EditableWidget):
        """Show a message next to an object, until the next click or MESSAGE_DURATION_MS."""
        x, y, width, height = self.transform.rect_to_view(_rect(item.mapRectToScene(item.obj_rect)))
        self._message = {"shown": True, "text": text, "x": round(x), "top": round(y), "bottom": round(y + height)}
        self._message_timer.start(MESSAGE_DURATION_MS)
        self.messageChanged.emit()

    def hide_message(self):
        if self._message["shown"]:
            self._message_timer.stop()
            self._message = {**self._message, "shown": False}
            self.messageChanged.emit()

    # --- the mouse ---

    def _set_cursor(self, cursor: Qt.CursorShape):
        if cursor != self._cursor:
            self._cursor = cursor
            self.cursorChanged.emit()

    def hover(self, x: Optional[float], y: Optional[float] = None):
        """The mouse is at a point of the view (None: it left it)."""
        self._hover = None if x is None else self.to_plate(x, y)

    def press(self, x: float, y: float, button: Qt.MouseButton, modifiers: Qt.KeyboardModifier):
        self.hide_message()
        if button != Qt.MouseButton.LeftButton or self.editor.session is None:
            return
        point = self.to_plate(x, y)
        if not self.editor.edit_mode:
            self._add_ripple(point)
            self.host.touch((point.x(), point.y()))
            return
        self._press_to_edit(point, QPointF(x, y), bool(modifiers & Qt.KeyboardModifier.ControlModifier))

    def _press_to_edit(self, point: QPointF, view_point: QPointF, ctrl: bool):
        editor = self.editor
        drag = _Drag(point, view_point)
        items = self.host.items_at(point)
        top = items[0] if items else None
        if top is not None and not editor.is_movable(top.obj_data):
            drag.locked = top
        target = next((item for item in items if editor.is_selectable(item.obj_data)), None)
        selected = list(editor.selected)
        if target is None:
            drag.band_base = selected if ctrl else []
            if not ctrl:
                editor.select([])
            drag.rubber = True
        else:
            obj = target.obj_data
            is_selected = any(obj is other for other in selected)
            if ctrl:
                editor.select([other for other in selected if other is not obj] if is_selected else [*selected, obj])
            elif is_selected:
                drag.narrow_to = obj
            else:
                editor.select([obj])
            # the pressed object moves only if it can (the others with it)
            if drag.locked is None and any(obj is other for other in editor.selected):
                for selected_obj in editor.selected:
                    item = self.host.item_of(selected_obj)
                    if item is not None and editor.is_movable(selected_obj):
                        drag.items.append((item, QPointF(item.pos())))
        self._drag = drag

    def move(self, x: float, y: float, modifiers: Qt.KeyboardModifier):
        self.hover(x, y)
        point = self.to_plate(x, y)
        if not self.editor.edit_mode:
            if self.host.is_pressing:
                self.host.touch((point.x(), point.y()))
            return
        drag = self._drag
        if drag is None:
            return
        far = (QPointF(x, y) - drag.view_start).manhattanLength() >= QGuiApplication.styleHints().startDragDistance()
        if drag.locked is not None:
            if far:
                # once per drag
                locked, drag.locked = drag.locked, None
                drag.items = []
                self._set_cursor(Qt.CursorShape.ForbiddenCursor)
                self.editor.objects.report_locked([locked.obj_data])
            return
        if drag.rubber:
            if far or drag.band is not None:
                self._update_band(drag, point)
            return
        if drag.items and (far or drag.moving):
            drag.moving = True
            drag.narrow_to = None
            self._move_items(drag, point, bool(modifiers & Qt.KeyboardModifier.AltModifier))

    def _move_items(self, drag: _Drag, point: QPointF, free: bool):
        dx, dy = round(point.x() - drag.start.x()), round(point.y() - drag.start.y())
        self._guides = ((), ())
        if len(drag.items) == 1 and self.editor.snap and not free:
            item, start = drag.items[0]
            dx, dy = self._snapped_delta(item, start, dx, dy)
        for item, start in drag.items:
            item.setPos(start.x() + dx, start.y() + dy)
        self.changed.emit()

    def _snapped_delta(self, item: EditableWidget, start: QPointF, dx: int, dy: int) -> Tuple[int, int]:
        """:return: the move of a single dragged object, snapped to the other objects or the grid; the guides to show"""
        parent = item.parentItem()
        origin = start if parent is None else parent.mapToScene(start)
        others = [
            Rect(other.scenePos().x(), other.scenePos().y(), other.obj_w, other.obj_h)
            for other in self.host.editable_items()
            if other is not item and other.isVisible()
        ]
        result = snap_rect(
            rect=Rect(origin.x() + dx, origin.y() + dy, item.obj_w, item.obj_h),
            others=others,
            bounds=Rect(*self._plate_rect()),
            grid=GRID_SIZE,
            threshold=ALIGNMENT_THRESHOLD,
        )
        self._guides = (result.guides_x, result.guides_y)
        return round(result.x - origin.x()), round(result.y - origin.y())

    def _update_band(self, drag: _Drag, point: QPointF):
        drag.band = QRectF(drag.start, point).normalized()
        path = QPainterPath()
        path.addRect(drag.band)
        touched = []
        for item in self.host.editable_items():
            if (
                item.isVisible()
                and self.editor.is_selectable(item.obj_data)
                and item.collidesWithPath(item.mapFromScene(path), Qt.ItemSelectionMode.IntersectsItemShape)
            ):
                touched.append(item.obj_data)
        wanted = [*drag.band_base, *[obj for obj in touched if not any(obj is other for other in drag.band_base)]]
        self.editor.select(wanted)
        self.changed.emit()

    def release(self, x: float, y: float, button: Qt.MouseButton):
        point = self.to_plate(x, y)
        if not self.editor.edit_mode:
            if self.host.is_pressing and button == Qt.MouseButton.LeftButton:
                self.host.lift((point.x(), point.y()))
            return
        drag, self._drag = self._drag, None
        self._set_cursor(Qt.CursorShape.ArrowCursor)
        self._guides = ((), ())
        if drag is None:
            return
        if drag.moving:
            moves = [(item.obj_data, item.pos().x(), item.pos().y()) for item, start in drag.items if item.pos() != start]
            if moves:
                self.editor.objects.move(moves)
            # refused or unchanged: the items go back to the draft
            self.host.refresh_items()
        elif drag.narrow_to is not None:
            self.editor.select([drag.narrow_to])
        self.changed.emit()

    def wheel(self, x: float, y: float, dx: int, dy: int, modifiers: Qt.KeyboardModifier) -> bool:
        """:return: whether the wheel did something: Ctrl zooms at the mouse, else it scrolls a plate larger than the view"""
        if modifiers & Qt.KeyboardModifier.ControlModifier:
            if dy:
                self.set_zoom(self.transform.zoom * (ZOOM_STEP if dy > 0 else 1 / ZOOM_STEP), (x, y))
            return True
        if modifiers & Qt.KeyboardModifier.ShiftModifier and not dx:
            dx, dy = dy, 0
        before = self.transform
        self.scroll(dx / 120 * WHEEL_SCROLL, dy / 120 * WHEEL_SCROLL)
        return self.transform != before

    # --- keys ---

    def key(self, key: int, modifiers: Qt.KeyboardModifier) -> bool:
        """:return: whether the key was the preview's: PgUp/PgDown go through the pages, the arrows nudge in Edit mode"""
        editor = self.editor
        if editor.session is None:
            return False
        plain = modifiers & ~Qt.KeyboardModifier.KeypadModifier
        if key in (Qt.Key.Key_PageUp.value, Qt.Key.Key_PageDown.value) and plain == Qt.KeyboardModifier.NoModifier:
            editor.step_page(-1 if key == Qt.Key.Key_PageUp.value else 1)
            return True
        arrow = _ARROWS.get(key)
        if arrow is not None and plain in (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ShiftModifier):
            if not editor.edit_mode or not editor.selected:
                return False
            step = NUDGE_STEP_LARGE if plain == Qt.KeyboardModifier.ShiftModifier else NUDGE_STEP
            editor.objects.nudge_selected(arrow[0] * step, arrow[1] * step)
            return True
        return False

    # --- ripples ---

    def _add_ripple(self, point: QPointF):
        if self.host.plate.contains(point):
            self._ripples.append(Ripple(x=point.x(), y=point.y(), started=time.monotonic()))
            self._ripple_timer.start()

    def _on_ripple_tick(self):
        self._ripples = active_ripples(self._ripples, time.monotonic())
        if not self._ripples:
            self._ripple_timer.stop()
        self.changed.emit()

    # --- painting ---

    def paint(self, painter: QPainter, width: float, height: float, canvas: QColor, selection: QColor):
        """Paints the view: the canvas, the plate with its objects, and on it the marks of the mode."""
        self.selection_color = QColor(selection)
        painter.fillRect(QRectF(0, 0, width, height), canvas)
        if self.editor.session is None:
            return
        transform = self.transform
        painter.save()
        painter.translate(transform.offset_x, transform.offset_y)
        painter.scale(transform.zoom, transform.zoom)
        plate = self.host.plate
        visible = QRectF(QPointF(*transform.to_plate(0, 0)), QPointF(*transform.to_plate(width, height)))
        painter.fillRect(plate, QColor("black"))
        editing = self.editor.edit_mode
        if editing and self.editor.snap:
            self._draw_grid(painter, plate.intersected(visible))
        self.host.scene().render(painter, visible, visible)
        if self.darkness:
            painter.fillRect(plate, QColor(0, 0, 0, self.darkness))
        self._draw_ripples(painter)
        self._draw_outside_plate(painter, plate)
        if editing:
            self._draw_selection(painter, selection)
            self._draw_guides(painter, plate, selection)
            self._draw_band(painter, selection)
        self._draw_hint(painter, plate)
        painter.restore()

    def render(self, scale: float = 1) -> QImage:
        """:return: the plate as this view shows it, in its resolution times `scale`: the objects with the selected ones framed"""
        plate = self.host.plate
        image = QImage(round(plate.width() * scale), round(plate.height() * scale), QImage.Format.Format_RGB32)
        image.fill(QColor("black"))
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.scale(scale, scale)
        self.host.scene().render(painter, plate, plate)
        if self.editor.edit_mode:
            self._draw_selection(painter, self.selection_color)
        painter.end()
        return image

    def _draw_grid(self, painter: QPainter, area: QRectF):
        # skip the grid if its points would be closer than a few pixels on screen
        if GRID_SIZE * self.transform.zoom < MIN_GRID_SPACING or area.isEmpty():
            return
        pen = QPen(QColor(255, 255, 255, 40))
        pen.setWidth(0)  # cosmetic: 1 screen pixel
        painter.setPen(pen)
        first_x = GRID_SIZE * int(area.left() // GRID_SIZE)
        first_y = GRID_SIZE * int(area.top() // GRID_SIZE)
        points = [
            QPointF(x, y)
            for x in range(max(0, first_x), int(area.right()) + 1, GRID_SIZE)
            for y in range(max(0, first_y), int(area.bottom()) + 1, GRID_SIZE)
        ]
        painter.drawPoints(points)

    def _draw_outside_plate(self, painter: QPainter, plate: QRectF):
        """Mark the parts of the objects that are outside of the screen with red stripes: the plate doesn't show them."""
        screen = QPainterPath()
        screen.addRect(plate)
        outside = QPainterPath()
        for item in self.host.editable_items():
            if item.isVisible():
                outside.addRect(item.mapRectToScene(item.obj_rect))
        outside = outside.subtracted(screen)
        if outside.isEmpty():
            return
        red = QColor(OUTSIDE_COLOR)
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        red.setAlpha(70)
        painter.setBrush(red)
        painter.drawPath(outside)
        painter.setBrush(QBrush(QColor(OUTSIDE_COLOR), Qt.BrushStyle.BDiagPattern))
        painter.drawPath(outside)
        painter.restore()

    def _draw_selection(self, painter: QPainter, color: QColor):
        """A dashed frame around each selected object (as the items of the widget window draw it)."""
        pen = QPen(color, 2, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for obj in self.editor.selected:
            item = self.host.item_of(obj)
            if item is not None and item.isVisible():
                painter.drawRect(item.mapRectToScene(item.obj_rect))

    def _draw_guides(self, painter: QPainter, plate: QRectF, color: QColor):
        guides_x, guides_y = self._guides
        if not guides_x and not guides_y:
            return
        pen = QPen(color)
        pen.setWidth(0)
        pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        for x in guides_x:
            painter.drawLine(QLineF(x, plate.top(), x, plate.bottom()))
        for y in guides_y:
            painter.drawLine(QLineF(plate.left(), y, plate.right(), y))

    def _draw_band(self, painter: QPainter, color: QColor):
        band = None if self._drag is None else self._drag.band
        if band is None:
            return
        fill = QColor(color)
        fill.setAlpha(40)
        pen = QPen(color)
        pen.setWidth(0)
        painter.setPen(pen)
        painter.setBrush(fill)
        painter.drawRect(band)

    def _draw_ripples(self, painter: QPainter):
        now = time.monotonic()
        # the ripples have a size on screen, the painter works in plate coordinates
        color = QColor(255, 255, 255)
        painter.setPen(Qt.PenStyle.NoPen)
        for ripple in self._ripples:
            radius = ripple.radius(now) / self.transform.zoom
            color.setAlphaF(0.5 * ripple.opacity(now))
            painter.setBrush(color)
            painter.drawEllipse(QPointF(ripple.x, ripple.y), radius, radius)

    def _draw_hint(self, painter: QPainter, plate: QRectF):
        """Why the page shows nothing, on the plate (an "Add object" button below it is QML's)."""
        text = self.editor.emptyHint["text"]
        if not text:
            return
        painter.setPen(QColor(255, 255, 255, 150))
        font = QFont(painter.font())
        font.setPixelSize(max(12, int(plate.height() / 20)))
        painter.setFont(font)
        text_rect = plate.adjusted(plate.width() * 0.1, 0, -plate.width() * 0.1, -plate.height() * 0.15)
        painter.drawText(text_rect, int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap), text)


def _rect(rect: QRectF) -> Tuple[float, float, float, float]:
    return rect.x(), rect.y(), rect.width(), rect.height()

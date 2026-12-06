"""
The item of QML that paints the plate (`PlateCanvas`, `import Ohcm.PreviewItems`): a `QQuickPaintedItem` that paints its
`view` (a `PlateView`, the one of the active tab) with the same `QPainter` code as the widget window's preview, and gives
it the mouse, the wheel and the keys. It knows the colors of the theme (`canvasColor`, `selectionColor`) and the rows the
floating bars take at its top and bottom (`topMargin`, `bottomMargin`), which fitting keeps free.

The type is registered once for the process (`register_types()`).
"""

from typing import Optional

from PyQt6 import sip
from PyQt6.QtCore import QObject, QPointF, Qt, pyqtProperty, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QHoverEvent, QKeyEvent, QMouseEvent, QPainter, QWheelEvent
from PyQt6.QtQml import qmlRegisterType
from PyQt6.QtQuick import QQuickItem, QQuickPaintedItem

from openhasp_config_manager.gui.quick.preview.view import PlateView

URI = "Ohcm.PreviewItems"
_registered = False


class PlateCanvas(QQuickPaintedItem):
    """See the module."""

    viewChanged = pyqtSignal()
    colorsChanged = pyqtSignal()
    marginsChanged = pyqtSignal()

    def __init__(self, parent: Optional[QQuickItem] = None):
        super().__init__(parent)
        self._view: Optional[PlateView] = None
        self._canvas = QColor("black")
        self._selection = QColor("white")
        self._top = 0
        self._bottom = 0
        self.setAcceptedMouseButtons(Qt.MouseButton.AllButtons)
        self.setAcceptHoverEvents(True)
        self.setActiveFocusOnTab(True)
        self.setAntialiasing(True)
        self.setRenderTarget(QQuickPaintedItem.RenderTarget.Image)
        self.widthChanged.connect(self._tell_viewport)
        self.heightChanged.connect(self._tell_viewport)

    # --- properties ---

    @pyqtProperty(QObject, notify=viewChanged)
    def view(self) -> Optional[PlateView]:
        return self._view

    @view.setter
    def view(self, view: Optional[QObject]):
        view = view if isinstance(view, PlateView) else None
        if view is self._view:
            return
        if self._view is not None and not sip.isdeleted(self._view):
            # (a view deleted with the backend when the window closes takes its connections with it)
            self._view.changed.disconnect(self.update)
            self._view.cursorChanged.disconnect(self._update_cursor)
        self._view = view
        if view is not None:
            view.changed.connect(self.update)
            view.cursorChanged.connect(self._update_cursor)
            self._tell_viewport()
            self._update_cursor()
        self.viewChanged.emit()
        self.update()

    @pyqtProperty(QColor, notify=colorsChanged)
    def canvasColor(self) -> QColor:
        return self._canvas

    @canvasColor.setter
    def canvasColor(self, color: QColor):
        if color != self._canvas:
            self._canvas = QColor(color)
            self.colorsChanged.emit()
            self.update()

    @pyqtProperty(QColor, notify=colorsChanged)
    def selectionColor(self) -> QColor:
        return self._selection

    @selectionColor.setter
    def selectionColor(self, color: QColor):
        if color != self._selection:
            self._selection = QColor(color)
            self.colorsChanged.emit()
            self.update()

    @pyqtProperty(int, notify=marginsChanged)
    def topMargin(self) -> int:
        return self._top

    @topMargin.setter
    def topMargin(self, margin: int):
        if margin != self._top:
            self._top = margin
            self.marginsChanged.emit()
            self._tell_viewport()

    @pyqtProperty(int, notify=marginsChanged)
    def bottomMargin(self) -> int:
        return self._bottom

    @bottomMargin.setter
    def bottomMargin(self, margin: int):
        if margin != self._bottom:
            self._bottom = margin
            self.marginsChanged.emit()
            self._tell_viewport()

    def _tell_viewport(self):
        if self._view is not None:
            self._view.set_viewport(self.width(), self.height(), self._top, self._bottom)

    def _update_cursor(self):
        if self._view is not None:
            self.setCursor(QCursor(Qt.CursorShape(self._view.cursor)))

    # --- painting ---

    def paint(self, painter: Optional[QPainter]):
        if painter is None:
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self._view is None:
            painter.fillRect(0, 0, int(self.width()), int(self.height()), self._canvas)
            return
        self._view.paint(painter, self.width(), self.height(), self._canvas, self._selection)

    # --- input ---

    def mousePressEvent(self, event: Optional[QMouseEvent]):
        if event is None or self._view is None:
            return
        self.forceActiveFocus(Qt.FocusReason.MouseFocusReason)
        position = event.position()
        self._view.press(position.x(), position.y(), event.button(), event.modifiers())
        event.accept()

    def mouseDoubleClickEvent(self, event: Optional[QMouseEvent]):
        # the second press of a double click came to mousePressEvent already: this event comes after it, for the same press
        if event is not None:
            event.accept()

    def mouseMoveEvent(self, event: Optional[QMouseEvent]):
        if event is None or self._view is None:
            return
        position = event.position()
        self._view.move(position.x(), position.y(), event.modifiers())
        event.accept()

    def mouseReleaseEvent(self, event: Optional[QMouseEvent]):
        if event is None or self._view is None:
            return
        position = event.position()
        self._view.release(position.x(), position.y(), event.button())
        event.accept()

    def hoverEnterEvent(self, event: Optional[QHoverEvent]):
        # the mouse came in (also from a floating bar that covers the canvas): it is somewhere before it moves
        self.hoverMoveEvent(event)

    def hoverMoveEvent(self, event: Optional[QHoverEvent]):
        if event is not None and self._view is not None:
            position: QPointF = event.position()
            self._view.hover(position.x(), position.y())

    def hoverLeaveEvent(self, event: Optional[QHoverEvent]):
        if self._view is not None:
            self._view.hover(None)

    def wheelEvent(self, event: Optional[QWheelEvent]):
        if event is None or self._view is None:
            return
        position = event.position()
        delta = event.angleDelta()
        if self._view.wheel(position.x(), position.y(), delta.x(), delta.y(), event.modifiers()):
            event.accept()
        else:
            event.ignore()

    def keyPressEvent(self, event: Optional[QKeyEvent]):
        if event is None:
            return
        if self._view is not None and self._view.key(event.key(), event.modifiers()):
            event.accept()
        else:
            event.ignore()


def register_types() -> None:
    """Registers `PlateCanvas` for QML as `Ohcm.PreviewItems` 1.0; once, as registrations are for the process."""
    global _registered
    if not _registered:
        _registered = True
        qmlRegisterType(PlateCanvas, URI, 1, 0, "PlateCanvas")

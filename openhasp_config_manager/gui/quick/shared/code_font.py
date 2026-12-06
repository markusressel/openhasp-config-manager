"""
The size of the font of the code views (`app.codeFont`): the source editor, the rendered view and the Page JSONL view
zoom it with Ctrl+wheel, and *Reset zoom* sets it back. One size for all of them, remembered for the next start. QML
multiplies it with the scale of the window (`Theme.scale`).
"""

from typing import Optional

from PyQt6.QtCore import QObject, QSettings, pyqtProperty, pyqtSignal, pyqtSlot

FONT_SIZE_KEY = "editor/font_size"
"""The key of the text editor of the earlier window, so the size the user has carries over."""
DEFAULT_FONT_SIZE = 10
MINIMUM_FONT_SIZE = 6
MAXIMUM_FONT_SIZE = 32


class CodeFont(QObject):
    """See the module."""

    sizeChanged = pyqtSignal()

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._size = QSettings().value(FONT_SIZE_KEY, DEFAULT_FONT_SIZE, type=int)

    @pyqtProperty(int, notify=sizeChanged)
    def size(self) -> int:
        """The point size of the code at the scale of 100 %."""
        return self._size

    @pyqtSlot(int)
    def zoom(self, delta: int):
        """`delta` points larger (or smaller), within the limits."""
        size = max(MINIMUM_FONT_SIZE, min(MAXIMUM_FONT_SIZE, self._size + delta))
        if size != self._size:
            self._size = size
            QSettings().setValue(FONT_SIZE_KEY, size)
            self.sizeChanged.emit()

    @pyqtSlot()
    def reset(self):
        self.zoom(DEFAULT_FONT_SIZE - self._size)

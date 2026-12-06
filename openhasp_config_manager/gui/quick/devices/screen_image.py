"""
`ScreenImage` (QML: `import OhcmDevicesNative`): a screenshot of a plate, scaled to fit its item and keeping its aspect
ratio, at whole pixels (port of `_ScreenImage` of `gui/qt/widgets/live_screen_view.py`).
"""

from PyQt6.QtCore import QRect, QRectF, pyqtProperty, pyqtSignal
from PyQt6.QtGui import QImage, QPainter
from PyQt6.QtQml import qmlRegisterType
from PyQt6.QtQuick import QQuickPaintedItem

URI = "OhcmDevicesNative"


def fitted(image_width: int, image_height: int, width: float, height: float) -> QRect:
    """:return: where an image goes in an area: as big as fits, keeping its aspect ratio, centered, at whole pixels"""
    if image_width <= 0 or image_height <= 0 or width <= 0 or height <= 0:
        return QRect()
    scale = min(width / image_width, height / image_height)
    w, h = max(1, int(image_width * scale)), max(1, int(image_height * scale))
    return QRect(int((width - w) // 2), int((height - h) // 2), w, h)


class ScreenImage(QQuickPaintedItem):
    """See the module. Shows nothing while `image` is null."""

    imageChanged = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._image = QImage()

    @pyqtProperty(QImage, notify=imageChanged)
    def image(self) -> QImage:
        return self._image

    @image.setter
    def image(self, image: QImage) -> None:
        self._image = QImage() if image is None else image
        self.imageChanged.emit()
        self.update()

    def paint(self, painter: QPainter) -> None:
        if self._image.isNull():
            return
        target = fitted(self._image.width(), self._image.height(), self.width(), self.height())
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(QRectF(target), self._image)


def register() -> None:
    qmlRegisterType(ScreenImage, URI, 1, 0, "ScreenImage")


# Qt keeps one registration per process; the import of the backend makes it, before any QML loads
register()

"""
The pictures of the splash screen (`openhasp_config_manager/gui/splash/`): `base.png`, the name, the line of color
under it, what the app does and the plate of the icon (`docs/images/icon.svg`), and `sprites.png`, the gleam that runs
along the line and the picture around the line, which rounds its ends. The geometry and the layout of the sprites are
those of `gui/splash/screen.py`; the colors those of the icon.

    .venv/bin/python scripts/splash.py
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PyQt6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QGuiApplication, QImage, QLinearGradient, QPainter  # noqa: E402
from PyQt6.QtGui import QPen, QRadialGradient  # noqa: E402
from PyQt6.QtSvg import QSvgRenderer  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from openhasp_config_manager.gui.splash import screen  # noqa: E402

ICON = ROOT / "docs" / "images" / "icon.svg"
NAME = "openhasp-config-manager"
TAGLINE = ("Design, check and deploy the pages", "of all your openHASP plates")
CYAN = "#3ec7e6"
AMBER = "#ffb43f"
TOP = "#1a1e24"
EDGE = "#262b33"
PLATE = QRectF(356, 50, 220, 220)


def painter_on(image: QImage) -> QPainter:
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    return painter


def name_font() -> QFont:
    """The font of the name, as large as fits the line under it."""
    font = QFont("Sans Serif")
    font.setWeight(QFont.Weight.Bold)
    for size in range(40, 10, -1):
        font.setPixelSize(size)
        if QFontMetricsF(font).horizontalAdvance(NAME) <= screen.LINE[2]:
            return font
    raise AssertionError("the name doesn't fit the line")


def base() -> QImage:
    width, height = screen.SIZE
    image = QImage(width, height, QImage.Format.Format_RGB32)
    painter = painter_on(image)
    whole = QRectF(0, 0, width, height)
    fill = QLinearGradient(whole.topLeft(), whole.bottomLeft())
    fill.setColorAt(0, QColor(TOP))
    fill.setColorAt(1, QColor(screen.BACKGROUND))
    painter.fillRect(whole, QBrush(fill))
    # a soft light behind the plate
    light = QRadialGradient(PLATE.center(), PLATE.width() * 0.75)
    light.setColorAt(0, QColor(62, 199, 230, 30))
    light.setColorAt(1, QColor(62, 199, 230, 0))
    painter.fillRect(whole, QBrush(light))
    QSvgRenderer(str(ICON)).render(painter, PLATE)
    painter.setPen(QColor("#f2f4f7"))
    painter.setFont(name_font())
    x, y, line_width, line_height = screen.LINE
    painter.drawText(QPointF(x - 1, y - 14), NAME)
    painter.setPen(Qt.PenStyle.NoPen)
    line = QLinearGradient(QPointF(x, 0), QPointF(x + line_width, 0))
    line.setColorAt(0, QColor(CYAN))
    line.setColorAt(1, QColor(AMBER))
    painter.setBrush(QBrush(line))
    painter.drawRoundedRect(QRectF(x, y, line_width, line_height), line_height / 2, line_height / 2)
    painter.setPen(QColor("#9aa3ae"))
    tagline = QFont("Sans Serif")
    tagline.setPixelSize(15)
    painter.setFont(tagline)
    for number, text in enumerate(TAGLINE):
        painter.drawText(QPointF(x, 176 + number * 20), text)
    painter.setPen(QPen(QColor(EDGE), 1))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRect(QRectF(0.5, 0.5, width - 1, height - 1))
    painter.end()
    return image


def ends(base: QImage, width: int, height: int) -> QImage:
    """The picture around the line, see-through where the line is: a pill, round at both ends."""
    x, y = screen.LINE[0], screen.LINE[1]
    pill = QImage(width, height, QImage.Format.Format_ARGB32)
    pill.fill(Qt.GlobalColor.transparent)
    painter = painter_on(pill)
    painter.setBrush(QColor("white"))
    painter.drawRoundedRect(QRectF(0, 0, width, height), height / 2, height / 2)
    painter.end()
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    for row in range(height):
        for column in range(width):
            color = base.pixelColor(x + column, y + row)
            color.setAlpha(255 - pill.pixelColor(column, row).alpha())
            image.setPixelColor(column, row, color)
    return image


def sheet(base: QImage) -> QImage:
    layout = screen.sprites()
    width = max(x + w for x, _, w, _ in layout.values())
    height = max(y + h for _, y, _, h in layout.values())
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = painter_on(image)
    # the gleam: white, brightest in its middle, nothing at its ends
    x, y, w, h = layout["gleam"]
    gleam = QLinearGradient(QPointF(x, 0), QPointF(x + w, 0))
    for at, alpha in ((0, 0), (0.5, 170), (1, 0)):
        gleam.setColorAt(at, QColor(255, 255, 255, alpha))
    painter.fillRect(QRectF(x, y, w, h), QBrush(gleam))
    x, y, w, h = layout["ends"]
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
    painter.drawImage(QPointF(x, y), ends(base, w, h))
    painter.end()
    return image


def main() -> None:
    app = QGuiApplication(sys.argv[:1])
    picture = base()
    for image, path in ((picture, screen.BASE), (sheet(picture), screen.SPRITES)):
        assert image.save(str(path)), f"could not write {path}"
        print(path)
    del app


if __name__ == "__main__":
    main()

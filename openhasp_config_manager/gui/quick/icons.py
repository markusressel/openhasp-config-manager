"""
The icons of QML: Material Design icons (QtAwesome's mdi6) as `image://icon/<name>`, e.g.
`icon.source: "image://icon/content-save"`. They are drawn white; a control tints them (`icon.color`, `Icon`, which is a
`ColorImage`), so one picture serves every theme. A plain `Image` that can't tint asks for its color:
`image://icon/content-save?color=%23ff0000` (any name or `#rrggbb` that `QColor` knows; `#` written as `%23`).
"""

from urllib.parse import parse_qs

import qtawesome as qta
from PyQt6.QtCore import QSize
from PyQt6.QtGui import QColor, QPixmap
from PyQt6.QtQuick import QQuickImageProvider

PROVIDER = "icon"
DEFAULT_SIZE = 24
DEFAULT_COLOR = "#ffffff"


def parse_icon_id(icon_id: str) -> tuple[str, str]:
    """The name and the color of an icon from the id of its URL (`content-save?color=%23ff0000`)."""
    name, _, query = icon_id.partition("?")
    colors = parse_qs(query).get("color")
    color = colors[0] if colors else DEFAULT_COLOR
    if not QColor.isValidColorName(color):
        raise ValueError(f"not a color: {color!r} (icon {name!r})")
    return name, color


class IconProvider(QQuickImageProvider):
    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Pixmap)

    def requestPixmap(self, id: str | None, requestedSize: QSize) -> tuple[QPixmap, QSize]:
        name, color = parse_icon_id(id or "")
        side = max(requestedSize.width(), requestedSize.height())
        side = side if side > 0 else DEFAULT_SIZE
        # in the pixels QML asks for: qtawesome would scale them by the ratio of the screen again (twice the size)
        pixmap = qta.icon(f"mdi6.{name}", color=color).pixmap(QSize(side, side), 1.0)
        return pixmap, pixmap.size()

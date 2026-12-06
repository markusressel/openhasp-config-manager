"""
What the color picker of `Ohcm.Controls` (`ColorPicker.qml`) asks of its `colors`: the channels of a color text, and the text
of a picked color written like the one before it. A backend that shows the picker has these two slots (`ColorTexts`, or
its own that call `color_channels` and `color_text`).
"""

from typing import Any, Dict

from PyQt6.QtCore import QObject, pyqtSlot
from PyQt6.QtGui import QColor

from openhasp_config_manager.gui.domain.colors import Argb, parse_color


def color_channels(text: str) -> Dict[str, Any]:
    """
    The channels (0..255) of the color of a text (`#RRGGBB`, a name), white if it is none (`valid` False): what the color
    picker starts with.
    """
    valid = QColor.isValidColorName(text)
    color = QColor(text) if valid else QColor(255, 255, 255)
    return {"valid": valid, "red": color.red(), "green": color.green(), "blue": color.blue(), "alpha": color.alpha()}


def color_text(before: str, red: int, green: int, blue: int, alpha: int) -> str:
    """A color picked, written like the color before it (its case, and with an alpha if it had one): `#RRGGBB`."""
    written = parse_color(before.strip())
    upper = True if written is None else written.upper
    has_alpha = written is not None and written.has_alpha
    return Argb(red, green, blue, alpha, upper, has_alpha).hex()


class ColorTexts(QObject):
    """The `colors` of a color picker: see the module."""

    @pyqtSlot(str, result="QVariantMap")
    def parseColor(self, text: str) -> Dict[str, Any]:
        return color_channels(text)

    @pyqtSlot(str, int, int, int, int, result=str)
    def colorText(self, before: str, red: int, green: int, blue: int, alpha: int) -> str:
        return color_text(before, red, green, blue, alpha)

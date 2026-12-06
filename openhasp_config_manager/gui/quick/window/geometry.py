"""
The size of the window between runs (from xtouch-daemon's `window/geometry.py`). Its own key: the widget window keeps
`window/geometry` as a blob of `QWidget.saveGeometry`, which a `QQuickWindow` can't read.
"""

from PyQt6.QtCore import QSettings
from PyQt6.QtQuick import QQuickWindow

SIZE_KEY = "window/quick_size"
MAXIMIZED_KEY = "window/quick_maximized"
MINIMUM_WINDOW = (960, 600)
"""The smallest size the window remembers (the widget window's minimum)."""


def restore_size(window: QQuickWindow) -> None:
    """Gives `window` the size of the last run, as far as the screen has room for it, and maximizes it if it was."""
    settings = QSettings()
    size = settings.value(SIZE_KEY)
    try:
        width, height = (int(part) for part in str(size).split("x"))
    except ValueError:
        width, height = 0, 0
    if width > 0 and height > 0:
        screen = window.screen()
        room = screen.availableGeometry() if screen is not None else None
        if room is not None:
            width, height = min(width, room.width()), min(height, room.height())
        window.resize(max(width, MINIMUM_WINDOW[0]), max(height, MINIMUM_WINDOW[1]))
    if settings.value(MAXIMIZED_KEY, False, type=bool):
        window.showMaximized()


def save_size(window: QQuickWindow) -> None:
    """Keeps the size of `window` for the next run (while it is windowed), and whether it is maximized."""
    settings = QSettings()
    maximized = window.visibility() == QQuickWindow.Visibility.Maximized
    settings.setValue(MAXIMIZED_KEY, maximized)
    if window.visibility() == QQuickWindow.Visibility.Windowed:
        settings.setValue(SIZE_KEY, f"{window.width()}x{window.height()}")

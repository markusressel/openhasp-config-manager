"""
The keys that need a filter on the whole application (from xtouch-daemon's `window/keys.py`): Undo and Redo go to the
shell also while a text field has the focus, so they undo the draft (or what the part with the focus undoes) and not
only the field. The fields of QML take the keys of their editing as `ShortcutOverride`; the filter lets that one go
unanswered, so the shortcut of the window fires. Copy, Paste, Delete stay the field's.
"""

from typing import Optional

from PyQt6.QtCore import QEvent, QObject
from PyQt6.QtGui import QKeyEvent, QKeySequence


class UndoKeys(QObject):
    def eventFilter(self, watched: Optional[QObject], event: Optional[QEvent]) -> bool:
        if (
            event is not None
            and event.type() == QEvent.Type.ShortcutOverride
            and isinstance(event, QKeyEvent)
            and (event.matches(QKeySequence.StandardKey.Undo) or event.matches(QKeySequence.StandardKey.Redo))
        ):
            # kept from the text fields: the shortcuts of the window undo and redo
            event.ignore()
            return True
        return False

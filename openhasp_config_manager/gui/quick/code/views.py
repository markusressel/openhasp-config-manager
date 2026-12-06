"""
What a `FileEditor` needs of the `TextEdit` that shows its file: its document, the selection, the viewport. `ItemView`
reads them from the item of QML (in a `Flickable`); `DocumentView` is a document without an item, for tests of the
editor without a window. Positions are those of the view (the text with the folds replaced by their placeholders).
"""

from typing import Optional, Tuple

from PyQt6.QtCore import Q_ARG, Q_RETURN_ARG, QMetaObject, QObject, QRectF, Qt
from PyQt6.QtGui import QTextDocument
from PyQt6.QtQuick import QQuickItem, QQuickTextDocument  # noqa: F401 (PyQt knows `textDocument` with it)


class TextView:
    """See the module."""

    document: QTextDocument

    def selection(self) -> Tuple[int, int]:
        """:return: (anchor, cursor): where the selection started and where the cursor is (the same without one)"""
        raise NotImplementedError

    def select(self, anchor: int, cursor: int) -> None:
        raise NotImplementedError

    def viewport(self) -> Tuple[float, float, float]:
        """:return: the top of the visible part of the text, its height and its width"""
        raise NotImplementedError

    def scroll_to(self, top: float) -> None:
        raise NotImplementedError

    def set_text(self, text: str) -> None:
        """Replace the whole text (not an edit: nothing reports it)."""
        raise NotImplementedError

    def has_focus(self) -> bool:
        raise NotImplementedError

    def rectangle(self, position: int) -> QRectF:
        """:return: the rectangle of the cursor at a position (x, top, 1 wide, the height of its line)"""
        raise NotImplementedError


class ItemView(TextView):
    """A `TextEdit` of QML in a `Flickable`."""

    def __init__(self, edit: QQuickItem, flick: QObject):
        self.edit = edit
        self.flick = flick
        self.document = edit.property("textDocument").textDocument()

    def selection(self) -> Tuple[int, int]:
        cursor = self.edit.property("cursorPosition")
        start, end = self.edit.property("selectionStart"), self.edit.property("selectionEnd")
        if start == end:
            return cursor, cursor
        return (start, end) if cursor == end else (end, start)

    def select(self, anchor: int, cursor: int) -> None:
        if (anchor, cursor) == self.selection():
            return
        self.edit.setProperty("cursorPosition", anchor)
        if anchor != cursor:
            QMetaObject.invokeMethod(self.edit, "moveCursorSelection", Qt.ConnectionType.DirectConnection, Q_ARG(int, cursor))

    def viewport(self) -> Tuple[float, float, float]:
        return self.flick.property("contentY"), self.flick.property("height"), self.flick.property("width")

    def set_text(self, text: str) -> None:
        # through the item, not `QTextDocument.setPlainText`: after that the TextEdit makes the nodes of the whole text
        # again at every change (30 ms instead of 2 ms a keystroke for 5,000 lines, Qt 6.12)
        self.edit.setProperty("text", text)

    def scroll_to(self, top: float) -> None:
        limit = max(self.flick.property("contentHeight") - self.flick.property("height"), 0)
        self.flick.setProperty("contentY", round(min(max(top, 0), limit)))

    def scroll_x_to(self, left: float) -> None:
        limit = max(self.flick.property("contentWidth") - self.flick.property("width"), 0)
        self.flick.setProperty("contentX", round(min(max(left, 0), limit)))

    def content_x(self) -> float:
        return self.flick.property("contentX")

    def has_focus(self) -> bool:
        return bool(self.edit.property("activeFocus"))

    def rectangle(self, position: int) -> QRectF:
        return QMetaObject.invokeMethod(
            self.edit, "positionToRectangle", Qt.ConnectionType.DirectConnection, Q_RETURN_ARG(QRectF), Q_ARG(int, position)
        )


class DocumentView(TextView):
    """A document without an item (tests): a selection of its own and a viewport of a given size."""

    def __init__(self, height: float = 600, width: float = 800, document: Optional[QTextDocument] = None):
        self.document = document if document is not None else QTextDocument()
        # as the document of a `TextEdit` (its `textMargin` is 0)
        self.document.setDocumentMargin(0)
        self._selection = (0, 0)
        self.top = 0.0
        self.height = height
        self.width = width
        self.focused = True

    def selection(self) -> Tuple[int, int]:
        limit = self.document.characterCount() - 1
        anchor, cursor = self._selection
        return min(anchor, limit), min(cursor, limit)

    def select(self, anchor: int, cursor: int) -> None:
        self._selection = (anchor, cursor)

    def viewport(self) -> Tuple[float, float, float]:
        return self.top, self.height, self.width

    def set_text(self, text: str) -> None:
        self.document.setPlainText(text)

    def scroll_to(self, top: float) -> None:
        self.top = max(top, 0)

    def scroll_x_to(self, left: float) -> None:
        pass

    def content_x(self) -> float:
        return 0.0

    def has_focus(self) -> bool:
        return self.focused

    def rectangle(self, position: int) -> QRectF:
        block = self.document.findBlock(position)
        layout = block.layout()
        rect = self.document.documentLayout().blockBoundingRect(block)
        line = layout.lineForTextPosition(position - block.position())
        if not line.isValid():
            return QRectF(0, rect.top(), 1, rect.height())
        x, _ = line.cursorToX(position - block.position())
        return QRectF(x, rect.top() + line.y(), 1, line.height())

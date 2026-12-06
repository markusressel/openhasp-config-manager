"""
A `FileEditor` on a `DocumentView` (no window): `Typist` does what the `TextEdit` of QML does with a key the editor
doesn't take itself (insert the text, delete a character, move the cursor), then tells the editor as the item would.
"""

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QTextCursor

from openhasp_config_manager.gui.domain.source.buffers import SourceBuffer
from openhasp_config_manager.gui.domain.source.syntax import Language, language_of
from openhasp_config_manager.gui.quick.code.file_editor import FileEditor
from openhasp_config_manager.gui.quick.code.views import DocumentView

NO = Qt.KeyboardModifier.NoModifier
CTRL = Qt.KeyboardModifier.ControlModifier
SHIFT = Qt.KeyboardModifier.ShiftModifier
ALT = Qt.KeyboardModifier.AltModifier


class Typist:
    def __init__(self, editor: FileEditor, view: DocumentView):
        self.editor = editor
        self.view = view

    @property
    def text(self) -> str:
        return self.editor.text

    @property
    def view_text(self) -> str:
        return self.view.document.toPlainText()

    def at(self, position: int, anchor: Optional[int] = None) -> "Typist":
        """Put the cursor at a position of the file (and select from `anchor`)."""
        self.editor.set_selection(position if anchor is None else anchor, position)
        return self

    def at_end_of(self, needle: str) -> "Typist":
        return self.at(self.text.index(needle) + len(needle))

    def _move(self, anchor: int, cursor: int):
        self.view.select(anchor, cursor)
        self.editor._on_cursor_moved()

    def _replace(self, start: int, end: int, text: str):
        cursor = QTextCursor(self.view.document)
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(text)
        self._move(start + len(text), start + len(text))

    def key(self, key: Qt.Key, modifiers: Qt.KeyboardModifier = NO, text: str = "") -> bool:
        """:return: whether the editor took the key itself"""
        if self.editor.key(int(key), int(modifiers.value if hasattr(modifiers, "value") else modifiers), text):
            return True
        anchor, cursor = self.view.selection()
        start, end = sorted((anchor, cursor))
        if key == Qt.Key.Key_Backspace:
            self._replace(start - 1 if start == end and start > 0 else start, end, "")
        elif key == Qt.Key.Key_Delete:
            self._replace(start, end + 1 if start == end else end, "")
        elif key == Qt.Key.Key_Left:
            self._move(max(cursor - 1, 0), max(cursor - 1, 0))
        elif key == Qt.Key.Key_Right:
            self._move(cursor + 1, cursor + 1)
        elif text and not modifiers & (CTRL | ALT):
            self._replace(start, end, text)
        self.editor.typed(text)
        return False

    def type(self, text: str):
        for char in text:
            if char == "\n":
                self.key(Qt.Key.Key_Return, text="\r")
            else:
                self.key(Qt.Key.Key_A, text=char)


def make_editor(text: str, path: Path = Path("/cfg/devices/d/page.jsonl"), language: Optional[Language] = None) -> Typist:
    """:return: a `Typist` of an editor of a file with `text` (not on disk), shown in a `DocumentView`"""
    buffer = SourceBuffer(path, text, text)
    editor = FileEditor(buffer, language or language_of(path))
    view = DocumentView()
    editor.attach_view(view)
    return Typist(editor, view)

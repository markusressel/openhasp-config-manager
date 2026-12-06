"""
Spike 2's editor: a QML TextEdit that shows the projection of a file (`projection.FoldedText`), with fold markers in the gutter,
typing through the mapping, and undo/redo of our own. Run it (from the repository root):

    XDG_CONFIG_HOME=$(mktemp -d) .venv/bin/python spikes/qml_code_editor/folding/demo.py

`measure.py` drives it offscreen.
"""

import sys
from pathlib import Path
from typing import Callable, List, Optional, Sequence

from PyQt6.QtCore import QObject, Qt, QTimer, QUrl, pyqtSlot
from PyQt6.QtGui import QColor, QTextCharFormat, QTextCursor, QTextDocument
from PyQt6.QtQuick import QQuickView

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(HERE), str(HERE.parent)]

from openhasp_config_manager.gui.domain.source.folding import Change, FoldedText  # noqa: E402

from openhasp_config_manager.gui.domain.source.structure import TextStructure  # noqa: E402
from openhasp_config_manager.gui.domain.source.syntax import Language  # noqa: E402
from openhasp_config_manager.gui.qt.widgets.code_editor.highlighter import SourceHighlighter  # noqa: E402

PARAGRAPH = " "


class FoldHighlighter(SourceHighlighter):
    """Our highlighter, plus a background for the placeholders of folds (they are in the view's text like any other text)."""

    def __init__(self, document: QTextDocument, folded: FoldedText):
        super().__init__(document, Language.JSONL)
        self._folded = folded
        self._placeholder = QTextCharFormat()
        self._placeholder.setBackground(QColor("#3c3f41"))
        self._placeholder.setForeground(QColor("#a9b7c6"))

    def highlightBlock(self, text: str):
        super().highlightBlock(text)
        if "…" not in text:
            return
        position = self.currentBlock().position()
        for column, char in enumerate(text):
            if char == "…":
                found = self._folded.placeholder_at(position + column)
                if found is not None:
                    fold, start = found
                    self.setFormat(start - position, len(fold.placeholder), self._placeholder)


class FoldingEditor(QObject):
    """Connects a TextEdit with a `FoldedText`: edits of the view go to the file, folds and undo change the view."""

    def __init__(self, view: QQuickView, text: str):
        super().__init__()
        self.view = view
        self.root = view.rootObject()
        self.edit = self.root.findChild(QObject, "edit")
        self.flick = self.root.findChild(QObject, "flick")
        self.document: QTextDocument = self.edit.property("textDocument").textDocument()
        self.document.setUndoRedoEnabled(False)
        self.folded = FoldedText(text)
        self.structure = TextStructure(Language.JSONL)
        self.structure.update(text)
        # attached before the text: 0.2 s instead of 2.7 s (Spike 1)
        self.highlighter = FoldHighlighter(self.document, self.folded)
        self._applying = False
        # frames rendered, and the frame after which the viewport is moved once more (see `_nudge`)
        self._frames = 0
        self._nudge_after: Optional[int] = None
        self.view.afterRendering.connect(self._count_frame, Qt.ConnectionType.DirectConnection)
        self.view.afterRendering.connect(self._nudge, Qt.ConnectionType.QueuedConnection)
        self._last_cursor = 0
        self._line_starts: Optional[List[int]] = None
        self.root.setProperty("controller", self)
        self.edit.setProperty("text", text)
        self.document.contentsChange.connect(self._on_contents_change)
        self.edit.cursorPositionChanged.connect(self._on_cursor_moved)
        self.flick.contentYChanged.connect(self.update_gutter)
        self.flick.heightChanged.connect(self.update_gutter)
        self.update_gutter()

    # --- folding ---

    def foldable(self) -> dict:
        """:return: first file line (0-based) -> last line of the objects that can be folded"""
        return {start - 1: end - 1 for start, end in self.structure.foldable()}

    def fold_range(self, first: int, last: int):
        """The file range a fold of the lines of an object covers: from the end of its first line to its last `}`."""
        starts = self.line_starts()
        start = starts[first + 1] - 1
        line = self.folded.text[starts[last] : starts[last + 1] - 1 if last + 1 < len(starts) else None]
        return start, starts[last] + len(line) - len(line.lstrip())

    def line_starts(self) -> List[int]:
        if self._line_starts is None:
            starts, position = [0], -1
            text = self.folded.text
            while (position := text.find("\n", position + 1)) >= 0:
                starts.append(position + 1)
            self._line_starts = starts
        return self._line_starts

    @pyqtSlot(int)
    def toggleLine(self, line: int):
        """Fold or unfold the object that starts at a file line (the gutter)."""
        fold = next((fold for fold in self.folded.folds if fold.line == line), None)
        if fold is not None:
            self.change_view(lambda: [self.folded.unfold(fold)])
        elif line in self.foldable():
            self.change_view(lambda: self.folded.fold_all([self.fold_range(line, self.foldable()[line])]))

    def fold_all(self, whole_text: bool = False):
        ranges = [self.fold_range(first, last) for first, last in self.foldable().items()]
        ranges = [r for r in ranges if not any(f.start == r[0] for f in self.folded.folds)]
        self.change_view(lambda: self.folded.fold_all(ranges), whole_text)

    def unfold_all(self, whole_text: bool = False):
        self.change_view(self.folded.unfold_all, whole_text)

    # --- the view ---

    def change_view(self, change: Callable[[], Sequence[Change]], whole_text: bool = False):
        """
        Fold or unfold (`change` changes the `FoldedText` and returns the changes of the view), keeping the cursor at its place
        in the file and the line at the top of the viewport at the top.
        """
        cursor_file = self._cursor_file
        top_line, offset = self._top()
        changes = change()
        if not changes:
            return
        self.apply(changes, self.folded.to_view(cursor_file, -1), whole_text)
        block = self.document.findBlockByNumber(self.folded.view_line(top_line))
        self.flick.setProperty("contentY", max(self.edit.positionToRectangle(block.position()).y() + offset, 0))
        self.update_gutter()
        if len(changes) > 1 or whole_text:
            # after the next frame, which is the first one with the changed text
            self._nudge_after = self._frames + 1

    def _count_frame(self):
        self._frames += 1

    def _nudge(self):
        """
        Works around TextEdit (Qt 6.12) drawing nothing after a large change of the document that also moves the viewport (fold
        all far down in the file; one object is fine): its nodes of the old text decide which blocks it skips. Moving the viewport after that frame
        makes it render the visible blocks again (`QQuickTextEditPrivate::transformChanged` -> `updateWholeDocument`).
        """
        if self._nudge_after is None or self._frames < self._nudge_after:
            return
        self._nudge_after = None
        y = self.flick.property("contentY")
        self.flick.setProperty("contentY", y + 1)
        self.flick.setProperty("contentY", y)

    def apply(self, changes: Sequence[Change], cursor: int, whole_text: bool = False):
        """Change the view: only the changed ranges, with a QTextCursor (or the whole text, to compare). Then put the cursor."""
        self._applying = True
        try:
            if whole_text:
                self.edit.setProperty("text", self.folded.view_text())
            else:
                text_cursor = QTextCursor(self.document)
                text_cursor.beginEditBlock()
                for change in changes:
                    text_cursor.setPosition(change.position)
                    text_cursor.setPosition(change.position + change.removed, QTextCursor.MoveMode.KeepAnchor)
                    text_cursor.insertText(change.text)
                text_cursor.endEditBlock()
        finally:
            self._applying = False
        self._line_starts = None
        self.structure.update(self.folded.text)
        self._set_cursor(cursor)
        self.update_gutter()

    @property
    def _cursor_file(self) -> int:
        return self.folded.to_file(self.edit.property("cursorPosition"), -1)

    def _top(self):
        """:return: the file line at the top of the viewport, and how far the viewport is scrolled into it"""
        y = self.flick.property("contentY")
        block = self.document.findBlock(self.edit.positionAt(0, y + 1))
        top = self.edit.positionToRectangle(block.position()).y()
        return self.folded.file_line(block.blockNumber()), y - top

    def _set_cursor(self, position: int):
        self._last_cursor = position
        self.edit.setProperty("cursorPosition", position)

    def _on_cursor_moved(self):
        """The cursor never stays inside a placeholder: it goes on to the edge in the direction it moved."""
        if self._applying:
            return
        position = self.edit.property("cursorPosition")
        found = self.folded.placeholder_at(position)
        if found is not None:
            fold, start = found
            target = start + len(fold.placeholder) if position > self._last_cursor else start
            selecting = self.edit.property("selectionStart") != self.edit.property("selectionEnd")
            self._last_cursor = target
            if selecting:
                self.edit.moveCursorSelection(target)
            else:
                self.edit.setProperty("cursorPosition", target)
            return
        if abs(position - self._last_cursor) != 1:
            self.folded.break_merge()
        self._last_cursor = position

    def _on_contents_change(self, position: int, removed: int, added: int):
        if self._applying:
            return
        # Qt may report more than what changed (a whole block, a format change): keep only what differs
        old = self.folded.view_slice(position, position + removed)
        new = self._document_text(position, position + added)
        if old == new:
            return
        same = 0
        while same < min(len(old), len(new)) and old[same] == new[same]:
            same += 1
        tail = 0
        while tail < min(len(old), len(new)) - same and old[-1 - tail] == new[-1 - tail]:
            tail += 1
        correction = self.folded.edit_view(position + same, len(old) - same - tail, new[same : len(new) - tail])
        self._line_starts = None
        if correction is not None:
            # changing the document inside its own signal confuses the TextEdit: after it, before the next frame
            QTimer.singleShot(0, lambda: self.apply([correction], correction.position))
            return
        self.structure.update(self.folded.text)
        self.update_gutter()

    def _document_text(self, start: int, end: int) -> str:
        cursor = QTextCursor(self.document)
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        return cursor.selectedText().replace(PARAGRAPH, "\n")

    # --- undo ---

    @pyqtSlot()
    def undo(self):
        result = self.folded.undo()
        if result is not None:
            self.apply([result[0]], result[1])

    @pyqtSlot()
    def redo(self):
        result = self.folded.redo()
        if result is not None:
            self.apply([result[0]], result[1])

    # --- the gutter ---

    def update_gutter(self):
        """The visible lines with their file line numbers and fold markers, from the layout of the view's document."""
        top = self.flick.property("contentY")
        height = self.flick.property("height")
        foldable = self.foldable()
        folded = {fold.line for fold in self.folded.folds}
        block = self.document.findBlock(self.edit.positionAt(0, top))
        layout = self.document.documentLayout()
        lines = []
        while block.isValid():
            rect = layout.blockBoundingRect(block)
            if rect.top() > top + height:
                break
            line = self.folded.file_line(block.blockNumber())
            marker = "▸" if line in folded else "▾" if line in foldable else ""
            lines.append({"number": line + 1, "line": line, "y": rect.top(), "height": rect.height(), "marker": marker})
            block = block.next()
        self.root.setProperty("gutterLines", lines)


def create(text: str, qml: Path = HERE / "Editor.qml") -> FoldingEditor:
    view = QQuickView()
    view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
    view.setSource(QUrl.fromLocalFile(str(qml)))
    assert not view.errors(), view.errors()
    view.resize(900, 700)
    view.show()
    return FoldingEditor(view, text)


def main():
    from PyQt6.QtWidgets import QApplication
    from spike import sample

    app = QApplication(sys.argv)
    editor = create(sample())
    editor.edit.forceActiveFocus()
    app.exec()


if __name__ == "__main__":
    main()

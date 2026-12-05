"""
Spike: can a code editor in Qt Quick do what `CodeEditor` (QPlainTextEdit) does? Run offscreen:

    QT_QPA_PLATFORM=offscreen ../../.venv/bin/python spike.py

Checks: our QSyntaxHighlighter on the document of a TextEdit, folding by hiding blocks, a gutter from the layout,
geometry for completion and hover, and the time of a keystroke in a long file, next to QPlainTextEdit.
"""

import statistics
import sys
import time
from pathlib import Path

from PyQt6.QtCore import QEvent, Qt, QUrl
from PyQt6.QtGui import QKeyEvent, QTextCursor
from PyQt6.QtQuick import QQuickView, QQuickWindow, QSGRendererInterface
from PyQt6.QtWidgets import QApplication, QPlainTextEdit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from openhasp_config_manager.gui.domain.source.syntax import Language  # noqa: E402
from openhasp_config_manager.gui.qt.widgets.code_editor.highlighter import SourceHighlighter  # noqa: E402

LINES = 5000


def sample() -> str:
    """A JSONL file of `LINES` lines: objects of 10 lines each, with templates and comments."""
    out = []
    for n in range(LINES // 10):
        out += [
            "{",
            f'  "page": {n % 9 + 1}, "id": {n % 200 + 1}, "obj": "btn",',
            '  "x": {{ p1b1.x + 10 }}, "y": 40,',
            '  "w": 120, "h": 50,',
            f'  "text": "Button {n}", // a comment',
            '  "bg_color": "#ff8800",',
            '  "text_font": 24,',
            '  "radius": 8,',
            '  "toggle": true',
            "}",
        ]
    return "\n".join(out)


def keystrokes(target, send, render, count=150):
    """Times `count` keystrokes (a letter typed, then removed), each until it is drawn."""
    times = []
    for i in range(count):
        key, text = (Qt.Key.Key_A, "a") if i % 2 == 0 else (Qt.Key.Key_Backspace, "")
        start = time.perf_counter()
        send(QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier, text))
        send(QKeyEvent(QEvent.Type.KeyRelease, key, Qt.KeyboardModifier.NoModifier, text))
        QApplication.processEvents()
        render()
        times.append((time.perf_counter() - start) * 1000)
    times.sort()
    return statistics.mean(times), times[int(len(times) * 0.95)], times[-1]


def gutter_lines(document, top: float, height: float):
    """The visible lines with their tops, from the layout of the document: what a gutter draws."""
    layout = document.documentLayout()
    lines = []
    block = document.begin()
    while block.isValid():
        if block.isVisible():
            rect = layout.blockBoundingRect(block)
            if rect.bottom() >= top and rect.top() <= top + height:
                lines.append({"number": block.blockNumber() + 1, "y": rect.top()})
            if rect.top() > top + height:
                break
        block = block.next()
    return lines


def main():
    QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.Software)
    app = QApplication(sys.argv)
    text = sample()
    results = {}

    # --- Qt Quick ---
    view = QQuickView()
    view.setSource(QUrl.fromLocalFile(str(Path(__file__).with_name("Editor.qml"))))
    assert not view.errors(), view.errors()
    view.show()
    root = view.rootObject()
    edit = root.findChild(object, "edit")
    document = edit.property("textDocument").textDocument()
    start = time.perf_counter()
    edit.setProperty("text", text)
    highlighter = SourceHighlighter(document, Language.JSONL)
    app.processEvents()
    view.grabWindow()
    results["quick: load + highlight + first frame"] = f"{(time.perf_counter() - start) * 1000:.0f} ms"
    formats = document.findBlockByNumber(1).layout().formats()
    results["quick: highlighter applies formats"] = f"{len(formats)} ranges on line 2"

    # folding: hide the 8 inner lines of 300 objects
    height_before = edit.property("contentHeight")
    y_before = edit.positionToRectangle(document.findBlockByNumber(3000).position()).y()
    for obj in range(300):
        for line in range(obj * 10 + 1, obj * 10 + 9):
            document.findBlockByNumber(line).setVisible(False)
    document.markContentsDirty(0, document.characterCount())
    app.processEvents()
    image = view.grabWindow()
    height_after = edit.property("contentHeight")
    y_after = edit.positionToRectangle(document.findBlockByNumber(3000).position()).y()
    results["quick: folding (contentHeight)"] = f"{height_before:.0f} -> {height_after:.0f}"
    results["quick: folding (y of line 3001)"] = f"{y_before:.0f} -> {y_after:.0f}"
    image.save(str(Path(__file__).with_name("folded.png")))

    # the gutter from the layout of the document
    start = time.perf_counter()
    lines = gutter_lines(document, 0, 700)
    root.setProperty("gutterLines", lines)
    app.processEvents()
    view.grabWindow().save(str(Path(__file__).with_name("gutter.png")))
    results["quick: gutter lines (first 3)"] = (
        f"{[line['number'] for line in lines[:3]]}, {len(lines)} lines, {(time.perf_counter() - start) * 1000:.1f} ms"
    )

    # unfold, then: completion and hover need the rectangle of a position and the position at a point
    for block_number in range(document.blockCount()):
        document.findBlockByNumber(block_number).setVisible(True)
    document.markContentsDirty(0, document.characterCount())
    app.processEvents()
    position = document.findBlockByNumber(2500).position() + 8
    rect = edit.positionToRectangle(position)
    back = edit.positionAt(rect.x() + 1, rect.y() + rect.height() / 2)
    results["quick: positionToRectangle / positionAt"] = f"{position} -> ({rect.x():.0f}, {rect.y():.0f}) -> {back}"

    # typing in the middle of the file
    edit.setProperty("cursorPosition", document.findBlockByNumber(2504).position() + 10)
    edit.forceActiveFocus()
    flick = root.findChild(object, "flick")
    flick.setProperty("contentY", edit.positionToRectangle(edit.property("cursorPosition")).y() - 300)
    app.processEvents()
    results["quick: keystroke mean / p95 / max"] = "%.1f / %.1f / %.1f ms" % keystrokes(
        edit, lambda e: QApplication.sendEvent(view, e), view.grabWindow
    )
    view.close()

    # --- Qt Widgets, the editor of today ---
    widget = QPlainTextEdit()
    widget.resize(900, 700)
    widget.show()
    start = time.perf_counter()
    widget.setPlainText(text)
    SourceHighlighter(widget.document(), Language.JSONL)
    app.processEvents()
    widget.grab()
    results["widgets: load + highlight + first frame"] = f"{(time.perf_counter() - start) * 1000:.0f} ms"
    cursor = widget.textCursor()
    cursor.setPosition(widget.document().findBlockByNumber(2504).position() + 10)
    widget.setTextCursor(cursor)
    widget.centerCursor()
    widget.setFocus()
    results["widgets: keystroke mean / p95 / max"] = "%.1f / %.1f / %.1f ms" % keystrokes(
        widget, lambda e: QApplication.sendEvent(widget, e), widget.grab
    )
    assert widget.textCursor().movePosition(QTextCursor.MoveOperation.Start)
    del highlighter

    for key, value in results.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()

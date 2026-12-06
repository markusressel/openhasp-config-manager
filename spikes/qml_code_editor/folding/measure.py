"""
Drives Spike 2's editor (`demo.py`) offscreen and measures folding as a projection. From the repository root:

    .venv/bin/python spikes/qml_code_editor/folding/measure.py

It runs offscreen, with a temporary XDG_CONFIG_HOME unless they are set. Every time is until the window is drawn again (`grabWindow`). Saves `folded.png` and `fold_all.png` next to this file.
"""

import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

from PyQt6.QtCore import QEvent, QPoint, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtTest import QTest
from PyQt6.QtQuick import QQuickWindow, QSGRendererInterface
from PyQt6.QtWidgets import QApplication

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from demo import create  # noqa: E402
from openhasp_config_manager.gui.domain.source.folding import FoldedText  # noqa: E402
from spike import keystrokes, sample  # noqa: E402


def timed(app, view, action, repeat: int = 1):
    """:return: ms of `action` until drawn, the median of `repeat` runs"""
    times = []
    for _ in range(repeat):
        start = time.perf_counter()
        action()
        app.processEvents()
        view.grabWindow()
        # a second frame: after a fold, the editor moves the viewport once more (`FoldingEditor._nudge`)
        app.processEvents()
        view.grabWindow()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.median(times)


def key(view, app, code, text="", modifiers=Qt.KeyboardModifier.NoModifier):
    QApplication.sendEvent(view, QKeyEvent(QEvent.Type.KeyPress, code, modifiers, text))
    QApplication.sendEvent(view, QKeyEvent(QEvent.Type.KeyRelease, code, modifiers, text))
    app.processEvents()


def main():
    os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp())
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.Software)
    app = QApplication(sys.argv)
    text = sample()
    results = {}

    start = time.perf_counter()
    editor = create(text)
    app.processEvents()
    editor.view.grabWindow()
    results["load 5,000 lines + highlight + first frame"] = f"{(time.perf_counter() - start) * 1000:.0f} ms"
    view, edit, folded = editor.view, editor.edit, editor.folded

    # scroll to line 2,500 and fold the object there and the ones above it in view
    editor.flick.setProperty("contentY", edit.positionToRectangle(editor.document.findBlockByNumber(2490).position()).y())
    edit.setProperty("cursorPosition", editor.document.findBlockByNumber(2504).position() + 6)
    app.processEvents()
    folds, unfolds = [], []
    for _ in range(20):
        folds.append(timed(app, view, lambda: editor.toggleLine(2500)))
        unfolds.append(timed(app, view, lambda: editor.toggleLine(2500)))
    results["fold / unfold one object (QTextCursor), median of 20"] = (
        f"{statistics.median(folds):.1f} / {statistics.median(unfolds):.1f} ms"
    )
    # the same with the whole view text set (the editor looks away: its FoldedText doesn't change)
    whole = FoldedText(text)
    editor._applying = True
    folds, unfolds = [], []
    for _ in range(5):
        whole.fold(*editor.fold_range(2500, 2509))
        folds.append(timed(app, view, lambda: edit.setProperty("text", whole.view_text())))
        whole.unfold_all()
        unfolds.append(timed(app, view, lambda: edit.setProperty("text", whole.view_text())))
    results["fold / unfold one object (whole text set), median of 5"] = (
        f"{statistics.median(folds):.1f} / {statistics.median(unfolds):.1f} ms"
    )
    editor._applying = False
    app.processEvents()

    # keep the cursor and the top line: fold the object with the cursor and the ones above it
    edit.setProperty("cursorPosition", editor.document.findBlockByNumber(2504).position() + 6)
    cursor_file = editor._cursor_file
    editor.flick.setProperty("contentY", edit.positionToRectangle(editor.document.findBlockByNumber(2490).position()).y())
    app.processEvents()
    top_before = editor._top()
    for line in (2480, 2490, 2500):
        editor.toggleLine(line)
    app.processEvents()
    results["after folding 3 objects: cursor in file / top line kept"] = (
        f"cursor {cursor_file} -> {editor._cursor_file} (moves to the fold's start {folded.folds[-1].start}), "
        f"top line {top_before} -> {editor._top()}"
    )
    view.grabWindow().save(str(HERE / "folded.png"))
    editor.unfold_all()

    # fold all, unfold all
    editor.flick.setProperty("contentY", edit.positionToRectangle(editor.document.findBlockByNumber(2490).position()).y())
    app.processEvents()
    results["fold all 500 objects (QTextCursor edit block)"] = "%.0f ms" % timed(app, view, editor.fold_all)
    view.grabWindow().save(str(HERE / "fold_all.png"))
    results["unfold all (QTextCursor edit block)"] = "%.0f ms" % timed(app, view, editor.unfold_all)
    results["fold all 500 objects (whole text set)"] = "%.0f ms" % timed(app, view, lambda: editor.fold_all(True))
    results["unfold all (whole text set)"] = "%.0f ms" % timed(app, view, lambda: editor.unfold_all(True))
    assert editor._document_text(0, editor.document.characterCount() - 1) == text

    # typing next to a fold: the object at line 2,500 folded, the cursor right before its placeholder
    edit.forceActiveFocus()
    editor.toggleLine(2500)
    fold = next(f for f in folded.folds if f.line == 2500)
    edit.setProperty("cursorPosition", folded.view_start(fold))
    editor.flick.setProperty("contentY", edit.positionToRectangle(edit.property("cursorPosition")).y() - 300)
    app.processEvents()
    results["keystroke next to a fold, mean / p95 / max"] = "%.1f / %.1f / %.1f ms" % keystrokes(
        edit, lambda e: QApplication.sendEvent(view, e), view.grabWindow
    )
    assert folded.text == text, "typing a letter and removing it again leaves the file as it was"
    editor.fold_all()
    fold = next(f for f in folded.folds if f.line == 2500)
    edit.setProperty("cursorPosition", folded.view_start(fold))
    app.processEvents()
    results["keystroke with all 500 folded, mean / p95 / max"] = "%.1f / %.1f / %.1f ms" % keystrokes(
        edit, lambda e: QApplication.sendEvent(view, e), view.grabWindow
    )
    editor.unfold_all()

    # undo after a fold: type a word, fold the object above, undo the word
    edit.setProperty("cursorPosition", editor.document.findBlockByNumber(2514).position() + 12)
    app.processEvents()
    for char in "hello":
        key(view, app, Qt.Key.Key_A + ord(char) - ord("a"), char)
    assert folded._undo[-1].added == "hello", "typing in a row is one step"
    editor.toggleLine(2500)
    undo = timed(app, view, lambda: key(view, app, Qt.Key.Key_Z, "", Qt.KeyboardModifier.ControlModifier))
    results["undo (Ctrl+Z) of a word after a fold"] = f"{undo:.1f} ms, file restored: {folded.text == text}, " + (
        f"fold kept: {any(f.line == 2500 for f in folded.folds)}"
    )
    redo = timed(
        app,
        view,
        lambda: key(view, app, Qt.Key.Key_Z, "", Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier),
    )
    results["redo (Ctrl+Shift+Z)"] = f"{redo:.1f} ms, word back: {'hello' in folded.text}"
    editor.undo()

    # typing into a placeholder: the fold opens, the file stays
    fold = next(f for f in folded.folds if f.line == 2500)
    view_start = folded.view_start(fold)
    edit.setProperty("cursorPosition", view_start + len(fold.placeholder))
    app.processEvents()
    key(view, app, Qt.Key.Key_Backspace)
    app.processEvents()
    results["backspace after a placeholder"] = (
        f"fold opened: {not any(f.line == 2500 for f in folded.folds)}, file unchanged: {folded.text == text}, "
        f"view = projection: {editor._document_text(0, editor.document.characterCount() - 1) == folded.view_text()}"
    )
    # cursor moved by the arrow keys over a placeholder
    editor.toggleLine(2500)
    fold = next(f for f in folded.folds if f.line == 2500)
    edit.setProperty("cursorPosition", folded.view_start(fold))
    app.processEvents()
    key(view, app, Qt.Key.Key_Right)
    after_right = edit.property("cursorPosition") - folded.view_start(fold)
    key(view, app, Qt.Key.Key_Left)
    after_left = edit.property("cursorPosition") - folded.view_start(fold)
    results["Right / Left over a placeholder (offset from its start)"] = f"{after_right} / {after_left}"
    # a selection over a placeholder, deleted: the folded text goes with it, undo brings it back
    start = folded.view_start(fold) - 1
    edit.select(start, folded.view_start(fold) + len(fold.placeholder) + 1)
    key(view, app, Qt.Key.Key_Delete)
    deleted = len(text) - len(folded.text)
    editor.undo()
    results["delete a selection over a placeholder, then undo"] = (
        f"{deleted} chars removed from the file, undo restores: {folded.text == text}"
    )

    # a click on the fold marker of the first visible object in the gutter
    editor.unfold_all()
    app.processEvents()
    view.grabWindow()
    first = next(line for line in editor.root.property("gutterLines") if line["marker"])
    y = int(first["y"] - editor.flick.property("contentY") + first["height"] / 2)
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(58, y))
    app.processEvents()
    results["click on a gutter marker"] = (
        f"line {first['line'] + 1} folded: {any(f.line == first['line'] for f in folded.folds)}"
    )

    for name, value in results.items():
        print(f"{name}: {value}")


if __name__ == "__main__":
    main()

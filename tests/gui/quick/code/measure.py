"""
Measures the Code view with a file of 5,000 lines (Spike 2's sample) in the window, like Spike 2's `measure.py`: loading
it, folding and unfolding, keystrokes, undo and redo, each until the window is drawn again. Not a test (pytest doesn't
collect it); from the repository root:

    QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/gui/quick/code/measure.py -q -s -p no:cacheprovider
"""

import statistics
import time

from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QGuiApplication, QKeyEvent

from tests.helpers import DEVICE_DIR

LINES = 5000


def sample() -> str:
    """A JSONL file of `LINES` lines: objects of 10 lines each, with templates and comments (Spike 2's sample)."""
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


def _frame(ui):
    QGuiApplication.processEvents()
    ui.window.grabWindow()
    QGuiApplication.processEvents()
    ui.window.grabWindow()


def _timed(ui, action, repeat=1):
    times = []
    for _ in range(repeat):
        start = time.perf_counter()
        action()
        _frame(ui)
        times.append((time.perf_counter() - start) * 1000)
    return statistics.median(times)


def _keys(ui, count=150):
    times = []
    for i in range(count):
        key, text = (Qt.Key.Key_A, "a") if i % 2 == 0 else (Qt.Key.Key_Backspace, "")
        start = time.perf_counter()
        for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            QGuiApplication.sendEvent(ui.window, QKeyEvent(kind, key, Qt.KeyboardModifier.NoModifier, text))
        QGuiApplication.processEvents()
        ui.window.grabWindow()
        times.append((time.perf_counter() - start) * 1000)
    times.sort()
    return statistics.mean(times), times[int(len(times) * 0.95)], times[-1]


def test_measure(make_window, cfg_root):
    from openhasp_config_manager.gui.quick.shared.config import in_thread

    ui = make_window(background=in_thread)
    big = cfg_root / DEVICE_DIR / "big.jsonl"
    text = sample()
    big.write_text(text)
    code = ui.app.code
    code.setMode("source")
    _frame(ui)
    results = {}

    start = time.perf_counter()
    code.open_file(big, 2500)
    ui.settle()
    _frame(ui)
    results["load 5,000 lines + first frame"] = (time.perf_counter() - start) * 1000
    editor = code.current_editor
    ui.window.resize(1000, 900)

    folds, unfolds = [], []
    for _ in range(20):
        folds.append(_timed(ui, lambda: editor.toggleFold(2491)))
        unfolds.append(_timed(ui, lambda: editor.toggleFold(2491)))
    results["fold / unfold one object"] = (statistics.median(folds), statistics.median(unfolds))
    results["fold all"] = _timed(ui, editor.foldAll)
    results["unfold all"] = _timed(ui, editor.unfoldAll)

    ui.focus("textEdit")
    editor.go_to(2495, 4)
    _frame(ui)
    results["keystroke mean / p95 / max"] = _keys(ui)
    assert editor.text == text
    editor.toggleFold(2491)
    editor.go_to(2490, 1)
    _frame(ui)
    results["keystroke next to a fold"] = _keys(ui)

    ui.focus("textEdit")
    for char in "hello":
        ui.type(char)
    results["undo"] = _timed(ui, lambda: code.edit("undo"))
    results["redo"] = _timed(ui, lambda: code.edit("redo"))
    for name, value in results.items():
        print("MEASURE", name, value)

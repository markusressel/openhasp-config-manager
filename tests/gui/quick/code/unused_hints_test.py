"""
The hints of unused variables in the Code view of the window: the analysis of the device finds them, the text dims them
and the card of the hover explains them, and they are hidden while the text differs from the one that was analyzed
(their lines would be wrong). The ports of `TestUnusedVariables` of `tests/gui/source_editor_window_test.py`.
"""

from pathlib import Path

import pytest
from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtTest import QTest

from tests.gui.quick.code.conftest import PAGE
from tests.helpers import DEVICE_DIR, copy_test_config, write_page

VARIABLES = "unused_one: 1\nunused_two: 2\n"


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    # written before the window loads the device
    root = copy_test_config(tmp_path, {f"{DEVICE_DIR}/vars.yaml": VARIABLES})
    write_page(root, PAGE)
    return root


@pytest.fixture
def variables(cfg_root) -> Path:
    return (cfg_root / DEVICE_DIR / "vars.yaml").resolve()


def _open(ui, path: Path):
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("source")
    assert ui.app.code.open_file(path, 1)
    ui.settle()
    return ui.app.code.editor_of(path)


def _hints(editor) -> list:
    return [(hint.line, hint.column) for line in (1, 2, 3) for hint in editor.hints_at(line)]


def test_unused_variables_are_dimmed_and_explained(ui, variables):
    # WHEN
    editor = _open(ui, variables)

    # THEN: a hint at each key
    assert _hints(editor) == [(1, 0), (2, 0)]

    # WHEN: the mouse rests on the first one
    rect = editor.view.rectangle(2)
    point = ui.item("textEdit").mapToScene(QPointF(rect.left() + 2, rect.center().y())).toPoint()
    ui.grab()
    QTest.mouseMove(ui.window, point)

    # THEN: the card says why
    ui.wait_until(lambda: ui.shows("hoverCard"), 1000)
    assert editor.hover["issues"] == [{"severity": "hint", "text": "Not used: no file of any device uses unused_one"}]


def test_the_hints_are_hidden_while_the_text_differs_from_the_analyzed_one(ui, variables):
    # GIVEN
    editor = _open(ui, variables)
    assert len(_hints(editor)) == 2
    ui.focus("textEdit")

    # WHEN: a line is added above
    ui.key(Qt.Key.Key_Return)

    # THEN: their lines would be wrong
    assert editor.text == "\n" + VARIABLES
    assert _hints(editor) == []

    # WHEN: it is the text again
    ui.key(Qt.Key.Key_Backspace)

    # THEN
    assert editor.text == VARIABLES
    assert _hints(editor) == [(1, 0), (2, 0)]

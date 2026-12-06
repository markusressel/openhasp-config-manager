"""The Code view in the Qt Quick window: tabs of files, Source / Split / Rendered, save, banners, find."""

import os
from pathlib import Path

from PyQt6.QtCore import Qt

SHOTS = os.environ.get("OHCM_SHOTS")
CTRL = Qt.KeyboardModifier.ControlModifier


def _shot(ui, name: str):
    if SHOTS:
        ui.grab(Path(SHOTS) / f"code_{name}.png")


class TestCodeView:
    def test_a_file_opens_in_a_tab(self, ui, page):
        code = ui.app.code
        code.setMode("source")

        assert code.open_file(page, 2)
        ui.settle()

        assert ui.shows("fileTab_editor.jsonl")
        assert ui.item("textEdit").property("text").startswith('{"page": 1')
        assert code.current_editor.cursor_line_column[0] == 2
        _shot(ui, "tab")

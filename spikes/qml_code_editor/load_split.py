"""
Where the time of loading a long file into a TextEdit goes: the text alone, the highlighter attached after the text, and
attached before it. Offscreen:

    QT_QPA_PLATFORM=offscreen ../../.venv/bin/python load_split.py
"""

import sys
import time
from pathlib import Path

from PyQt6.QtCore import QUrl
from PyQt6.QtQuick import QQuickView, QQuickWindow, QSGRendererInterface
from PyQt6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from openhasp_config_manager.gui.domain.source.syntax import Language  # noqa: E402
from openhasp_config_manager.gui.qt.widgets.code_editor.highlighter import SourceHighlighter  # noqa: E402
from spike import sample  # noqa: E402


def run(app: QApplication, text: str, label: str, highlight: str | None):
    view = QQuickView()
    view.setSource(QUrl.fromLocalFile(str(Path(__file__).with_name("Editor.qml"))))
    view.show()
    edit = view.rootObject().findChild(object, "edit")
    document = edit.property("textDocument").textDocument()
    highlighters = []
    start = time.perf_counter()
    if highlight == "before":
        highlighters.append(SourceHighlighter(document, Language.JSONL))
    edit.setProperty("text", text)
    app.processEvents()
    loaded = time.perf_counter()
    if highlight == "after":
        highlighters.append(SourceHighlighter(document, Language.JSONL))
    app.processEvents()
    highlighted = time.perf_counter()
    view.grabWindow()
    drawn = time.perf_counter()
    print(
        f"{label}: text {1000 * (loaded - start):.0f} ms, highlight {1000 * (highlighted - loaded):.0f} ms, "
        f"frame {1000 * (drawn - highlighted):.0f} ms"
    )
    view.close()


def main():
    QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.Software)
    app = QApplication(sys.argv)
    text = sample()
    run(app, text, "no highlighter", None)
    run(app, text, "highlighter after", "after")
    run(app, text, "highlighter before", "before")


if __name__ == "__main__":
    main()

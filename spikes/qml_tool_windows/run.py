"""
Spike 3: tool windows in Qt Quick. Run it on the desktop:

    ../../.venv/bin/python run.py

The arrangement is remembered in QSettings (`spike/tool_windows`) of the organization "openhasp-config-manager-spike".
`driver.py` runs it offscreen and measures it.
"""

import os
import sys
from pathlib import Path
from dataclasses import dataclass
from typing import List

from PyQt6.QtCore import QCoreApplication, QUrl
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQml import QQmlApplicationEngine
from PyQt6.QtQuick import QQuickWindow

sys.path.insert(0, str(Path(__file__).resolve().parent))

from backend import ToolWindows  # noqa: E402

QML = Path(__file__).resolve().parent / "qml" / "Main.qml"


@dataclass
class Spike:
    app: QGuiApplication
    engine: QQmlApplicationEngine
    rails: ToolWindows
    window: QQuickWindow
    # QML warnings after the start (the start fails on any)
    warnings: List[str]


def start(argv: List[str], motion: bool = True) -> Spike:
    """The application, the engine, the backend and the window, shown. Warnings of QML while loading end it."""
    QCoreApplication.setOrganizationName("openhasp-config-manager-spike")
    QCoreApplication.setApplicationName("qml-tool-windows")
    # PyQt6 has no QQuickStyle
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Fusion")
    app = QGuiApplication(argv)
    engine = QQmlApplicationEngine()
    warnings = []
    engine.warnings.connect(lambda errors: warnings.extend(error.toString() for error in errors))
    engine.rootContext().setContextProperty("spikeMotion", motion)
    rails = ToolWindows(parent=app)
    engine.setInitialProperties({"rails": rails})
    engine.load(QUrl.fromLocalFile(str(QML)))
    if not engine.rootObjects():
        raise SystemExit("\n".join(warnings) or "Main.qml didn't load")
    window = engine.rootObjects()[0]
    app.processEvents()
    if warnings:
        raise SystemExit("QML warnings:\n" + "\n".join(warnings))
    return Spike(app, engine, rails, window, warnings)


def main():
    spike = start(sys.argv)
    sys.exit(spike.app.exec())


if __name__ == "__main__":
    main()

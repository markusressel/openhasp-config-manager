"""
The application in Qt Quick: `App`, the root object QML gets (`app` in `Main.qml`), with a backend per part of the
window; `run_quick` shows the window until it closes. Started with `OHCM_GUI=quick openhasp-config-manager gui`
(`cli/gui.py`); the widget window (`gui/qt`) stays the default until the switch-over (`docs/qt-quick-migration.md`).

Each part of the window gets a backend here and its QML in a module of its own (`qml/Ohcm/<Part>`). The window is a
placeholder so far: the shell, the tool window rails and the backends that own shared state come next.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Optional

from PyQt6 import sip
from PyQt6.QtCore import QCoreApplication, QObject, Qt, pyqtProperty
from PyQt6.QtQml import QQmlApplicationEngine
from PyQt6.QtQuick import QQuickWindow
from PyQt6.QtWidgets import QApplication

from openhasp_config_manager.gui.quick.engine import make_engine
from openhasp_config_manager.gui.quick.window.commands import Commands
from openhasp_config_manager.gui.quick.window.menus import window_menus
from openhasp_config_manager.gui.quick.window.tool_windows import ToolWindows
from openhasp_config_manager.gui.splash import mark, step
from openhasp_config_manager.manager import ConfigManager

log = logging.getLogger(__name__)

WINDOW_MODULE = "Ohcm.Window"
"""The QML module of the window, with `Main.qml`."""


def name_application() -> None:
    """QSettings (the theme, the window) go where the widget window keeps them (`create_application_settings`)."""
    QCoreApplication.setOrganizationName("openhasp-config-manager")
    QCoreApplication.setApplicationName("openhasp-config-manager")


@dataclass
class Dependencies:
    """What the application reaches outside of itself; tests give others."""

    config_manager: ConfigManager
    """The config directory the window edits."""
    extra: dict[str, object] = field(default_factory=dict)
    """What a part needs that is not here yet (fakes of tests); a part that keeps needing it gets a field."""


class App(QObject):
    """The root of what QML shows: the config directory and the backend of each part (see the module)."""

    def __init__(self, deps: Dependencies) -> None:
        super().__init__()
        self.deps = deps
        self._parts: dict[str, QObject] = {}
        """The backends of the parts by their names (none yet), each parented to the app."""
        self._commands = Commands(self)
        self._tool_windows = ToolWindows(parent=self)
        self._tool_windows.register_commands(self._commands)
        self._commands.set_menus(window_menus(self._tool_windows.menu_views()))

    @pyqtProperty(str, constant=True)
    def configDir(self) -> str:
        """The config directory, as the user gave it."""
        return str(self.deps.config_manager.cfg_root)

    @pyqtProperty(QObject, constant=True)
    def commands(self) -> Commands:
        """The menus as data and what their entries do (`window/commands.py`)."""
        return self._commands

    @pyqtProperty(QObject, constant=True)
    def toolWindows(self) -> ToolWindows:
        """The views around the center and their rails (`window/tool_windows.py`)."""
        return self._tool_windows

    @pyqtProperty("QVariantMap", constant=True)
    def parts(self) -> dict[str, QObject]:
        """The backends of the parts by their names: `app.parts.<name>` in QML."""
        return dict(self._parts)


class QmlError(RuntimeError):
    """QML that doesn't load: a mistake of ours, raised at once (tests fail on it)."""


def load_window(app: App, engine: QQmlApplicationEngine) -> QQuickWindow:
    """Loads the window (`Ohcm.Window/Main.qml`) for `app` into `engine`; raises `QmlError` for QML that fails."""
    problems: list[str] = []
    # only while it loads: later warnings go to the log (`qtlog`), not into a list that grows as long as the window runs
    listening = engine.warnings.connect(lambda warnings: problems.extend(warning.toString() for warning in warnings))
    engine.setInitialProperties({"app": app})
    engine.loadFromModule(WINDOW_MODULE, "Main")
    engine.warnings.disconnect(listening)
    roots = engine.rootObjects()
    if not roots or problems:
        raise QmlError("\n".join(problems) or "the window did not load")
    window = roots[0]
    assert isinstance(window, QQuickWindow)
    return window


def close_window(engine: QQmlApplicationEngine, app: App) -> None:
    """
    Ends the window: the QML (the engine with its windows) goes before the backends it binds to. A binding that reads a
    backend that is gone logs "Cannot read property ... of null", and a call into one a conversion error.
    """
    if not sip.isdeleted(engine):
        for root in engine.rootObjects():
            if isinstance(root, QQuickWindow):
                root.close()
        sip.delete(engine)
    if not sip.isdeleted(app):
        sip.delete(app)


def run_quick(qapp: QApplication, deps: Dependencies, shown: Optional[Callable[[], None]] = None) -> int:
    """
    Shows the window until it is closed, in `qapp` (made by `cli/gui.py`, with the asyncio loop of `async_bridge`
    running). The first frame of the window calls `shown` (it ends the splash screen).
    """
    from openhasp_config_manager.gui.quick import errors, qtlog

    errors.install()
    qtlog.install()
    with step("Preparing the window"):
        app = App(deps)
    mark("the backends")
    with step("Building the window"):
        engine = make_engine()
        window = load_window(app, engine)
    mark("the QML of the window")
    if shown is not None:
        when_drawn(window, shown)
    code = qapp.exec()
    close_window(engine, app)
    return code


def when_drawn(window: QQuickWindow, drawn: Callable[[], None]) -> None:
    """Calls `drawn` once, after the first frame of `window` is on the screen."""
    done = False

    def first_frame() -> None:
        nonlocal done
        if done:
            return
        done = True
        # not called again for every frame as long as the window lives (frames swapped meanwhile are queued: `done`)
        window.frameSwapped.disconnect(connection)
        drawn()

    # Qt may swap the frames in its thread of rendering: queued, `first_frame` runs in this one
    connection = window.frameSwapped.connect(first_frame, Qt.ConnectionType.QueuedConnection)

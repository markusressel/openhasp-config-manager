"""
The application in Qt Quick: `App`, the root object QML gets (`app` in `Main.qml`), with a backend per part of the
window; `run_quick` shows the window until it closes. Started with `OHCM_GUI=quick openhasp-config-manager gui`
(`cli/gui.py`); the widget window (`gui/qt`) stays the default until the switch-over (`docs/qt-quick-migration.md`).

Each part of the window gets a backend here and its QML in a module of its own (`qml/Ohcm/<Part>`). The owners of shared
state are direct attributes (`docs/qt-quick-phase-1b.md`): `config` (the config directory, its devices, changes on disk),
`drafts` (Python only), `plates` (connections and Live preview), `tabs` (the tabs and their `EditorState`s), `dialogs`,
`status` and `ui_session` (Python only); `commands` (the menus as data) and `toolWindows` (the views around the center).
The center of the window is a placeholder so far: the shell comes next.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Optional

from PyQt6 import sip
from PyQt6.QtCore import QCoreApplication, QObject, QSettings, Qt, pyqtProperty
from PyQt6.QtQml import QQmlApplicationEngine
from PyQt6.QtQuick import QQuickWindow
from PyQt6.QtWidgets import QApplication

from openhasp_config_manager.gui.qtcore.operations import OperationStatus
from openhasp_config_manager.gui.qtcore.ui_session_store import UiSessionStore
from openhasp_config_manager.gui.quick.engine import make_engine
from openhasp_config_manager.gui.quick.shared.config import Background, ConfigDirectory, in_thread
from openhasp_config_manager.gui.quick.shared.drafts import Drafts
from openhasp_config_manager.gui.quick.shared.plates import Plates
from openhasp_config_manager.gui.quick.shared.tabs import Tabs
from openhasp_config_manager.gui.quick.window.dialogs import Asker, Dialogs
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
    dialogs: Optional[Asker] = None
    """Asks the user (tests give a `FakeDialogs`); None for the dialogs of the window (`Dialogs`)."""
    settings: Optional[QSettings] = None
    """Where the UI session is kept; None for `QSettings()`."""
    ui_session: Optional[UiSessionStore] = None
    """What is remembered for the next start (tests: `UiSessionStore.in_memory()`); None for the one in `settings`."""
    watch: bool = True
    """Follow changes of the config directory on disk."""
    background: Background = in_thread
    """Runs the analysis of the directory and the loading of devices; tests make it synchronous (`config.at_once`)."""
    extra: dict[str, object] = field(default_factory=dict)
    """What a part needs that is not here yet (fakes of tests); a part that keeps needing it gets a field."""


class App(QObject):
    """The root of what QML shows: the config directory and the backend of each part (see the module)."""

    def __init__(self, deps: Dependencies) -> None:
        super().__init__()
        self.deps = deps
        config_manager = deps.config_manager
        self._status = OperationStatus(self)
        self.asker: Asker = deps.dialogs if deps.dialogs is not None else Dialogs(self)
        """What asks the user: `dialogs`, or the fake of a test."""
        # QML binds to a `Dialogs` also while a test answers through a fake (which shows nothing)
        self._dialogs = self.asker if isinstance(self.asker, Dialogs) else Dialogs(self)
        self.ui_session = deps.ui_session or UiSessionStore(config_manager.cfg_root, deps.settings or QSettings())
        """What is remembered for the next start, for the config directory (Python only)."""
        self._config = ConfigDirectory(config_manager, background=deps.background, watch=deps.watch, parent=self)
        self.drafts = Drafts(config_manager, self._status, parent=self)
        """The `ConfigDraft` and the drafts of the devices (Python only)."""
        self._plates = Plates(self._status, self.asker, lambda: self._config.deviceNames, parent=self)
        self._config.devicesChanged.connect(self._plates.rowsChanged)
        self._tabs = Tabs(self._config, self.drafts, self._plates, self._status, self.asker, self.ui_session, parent=self)
        self._commands = Commands(self)
        self._tool_windows = ToolWindows(parent=self)
        self._tool_windows.register_commands(self._commands)
        self._commands.set_menus(window_menus(self._tool_windows.menu_views()))

    def start(self) -> None:
        """Analyze the config directory and open the tabs of the last session (in the background)."""
        self._config.start()

    def shutdown(self) -> None:
        """The window closed: stop watching, close the connections."""
        self._config.stop()
        self._plates.stop()

    @pyqtProperty(str, constant=True)
    def configDir(self) -> str:
        """The config directory, as the user gave it."""
        return str(self.deps.config_manager.cfg_root)

    @pyqtProperty(QObject, constant=True)
    def config(self) -> ConfigDirectory:
        return self._config

    @pyqtProperty(QObject, constant=True)
    def tabs(self) -> Tabs:
        return self._tabs

    @pyqtProperty(QObject, constant=True)
    def plates(self) -> Plates:
        return self._plates

    @pyqtProperty(QObject, constant=True)
    def dialogs(self) -> Dialogs:
        """The dialog of the window (`DialogHost.qml`). Python code asks through `asker`."""
        return self._dialogs

    @pyqtProperty(QObject, constant=True)
    def status(self) -> OperationStatus:
        return self._status

    @pyqtProperty(QObject, constant=True)
    def commands(self) -> Commands:
        """The menus as data and what their entries do (`window/commands.py`)."""
        return self._commands

    @pyqtProperty(QObject, constant=True)
    def toolWindows(self) -> ToolWindows:
        """The views around the center and their rails (`window/tool_windows.py`)."""
        return self._tool_windows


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
        app.shutdown()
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
        app.start()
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

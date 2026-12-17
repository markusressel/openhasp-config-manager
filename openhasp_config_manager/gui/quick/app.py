"""
The application in Qt Quick: `App`, the root object QML gets (`app` in `Main.qml`), with a backend per part of the
window; `run_quick` shows the window (through `launch.Launcher`, which replaces it for another config directory) until it closes. Started with `openhasp-config-manager gui` (`cli/gui.py`).

Each part of the window gets a backend here and its QML in a module of its own (`qml/Ohcm/<Part>`). The owners of shared
state are direct attributes (`docs/development/qt-quick-phase-1b.md`): `config` (the config directory, its devices, changes on disk),
`drafts` (Python only), `plates` (connections and Live preview), `tabs` (the tabs and their `EditorState`s), `dialogs`,
`status` and `ui_session` (Python only); `commands` (the menus as data) and `toolWindows` (the views around the center).
The window's own backends: `shell` (the menus' commands, focus, closing), `statusBar` and `draftActions`; `state_file`
writes the state file for other tools (Python only). The backends
of the parts (`preview`, `properties`, `code`, `files`, `devices`, `liveDevice`, `logs`) are stubs until Phase 2 fills
them in, each in its own package (`gui/quick/<part>/`); they show their views with `toolWindows.provide`.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

from PyQt6 import sip
from PyQt6.QtCore import QCoreApplication, QObject, QSettings, Qt, pyqtProperty
from PyQt6.QtQml import QQmlApplicationEngine
from PyQt6.QtQuick import QQuickWindow
from PyQt6.QtWidgets import QApplication

from openhasp_config_manager.gui.qtcore.operations import OperationStatus
from openhasp_config_manager.gui.qtcore.ui_session_store import UiSessionStore
from openhasp_config_manager.gui.quick.shared.code_font import CodeFont
from openhasp_config_manager.gui.quick.shared.config import Background, ConfigDirectory, in_thread
from openhasp_config_manager.gui.quick.shared.drafts import Drafts
from openhasp_config_manager.gui.quick.shared.plates import Plates
from openhasp_config_manager.gui.quick.shared.tabs import Tabs
from openhasp_config_manager.gui.quick.window.dialogs import Asker, Dialogs
from openhasp_config_manager.gui.quick.window.commands import Commands
from openhasp_config_manager.gui.quick.code.backend import CodeBackend
from openhasp_config_manager.gui.quick.devices.backend import DevicesBackend
from openhasp_config_manager.gui.quick.devices.live_device import LiveDeviceBackend
from openhasp_config_manager.gui.quick.devices.logs import LogsBackend
from openhasp_config_manager.gui.quick.files.backend import FilesBackend
from openhasp_config_manager.gui.quick.preview.backend import PreviewBackend
from openhasp_config_manager.gui.quick.properties.backend import PropertiesBackend
from openhasp_config_manager.gui.quick.window.draft_actions import DraftActions
from openhasp_config_manager.gui.quick.window.shell import Shell
from openhasp_config_manager.gui.quick.window.state_file import StateFile
from openhasp_config_manager.gui.quick.window.status import StatusBar
from openhasp_config_manager.gui.quick.window.tool_windows import ToolWindows
from openhasp_config_manager.gui.splash import mark, step
from openhasp_config_manager.manager import ConfigManager

if TYPE_CHECKING:
    from openhasp_config_manager.gui.domain.config_dirs import StartChoice
    from openhasp_config_manager.gui.quick.launch import Launcher

log = logging.getLogger(__name__)

WINDOW_MODULE = "Ohcm.Window"
"""The QML module of the window, with `Main.qml`."""


def name_application() -> None:
    """QSettings (the theme, the window) go where the earlier window kept them, so existing settings carry over."""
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
    state_file: bool = True
    """Write the state file into the config directory (`window/state_file.py`); tests that don't check it leave it out."""
    recent_dirs: tuple[str, ...] = ()
    """The other config directories that File > Open recent offers."""
    extra: dict[str, object] = field(default_factory=dict)
    """What a part needs that is not here yet (fakes of tests); a part that keeps needing it gets a field."""


class App(QObject):
    """The root of what QML shows: the config directory and the backend of each part (see the module)."""

    def __init__(self, deps: Dependencies) -> None:
        super().__init__()
        self.deps = deps
        self._shut_down = False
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
        self._code_font = CodeFont(parent=self)
        self._commands = Commands(self)
        self._tool_windows = ToolWindows(parent=self)
        self._tool_windows.register_commands(self._commands)
        # before the parts, which follow it (the problems of a deployment)
        self._draft_actions = DraftActions(self)
        self._draft_actions.register_commands(self._commands)
        # the parts: each shows its views and registers its commands
        self._preview = PreviewBackend(self)
        self._properties = PropertiesBackend(self)
        self._code = CodeBackend(self)
        self._files = FilesBackend(self)
        self._devices = DevicesBackend(self)
        self._live_device = LiveDeviceBackend(self)
        self._logs = LogsBackend(self)
        self._status_bar = StatusBar(self)
        parts = [self._preview, self._properties, self._code, self._files, self._devices, self._live_device, self._logs]
        self._shell = Shell(self, parts)
        # tells tools that edit the config files next to the window what the user has open
        self.state_file: Optional[StateFile] = StateFile(self, parent=self) if deps.state_file else None

    def start(self) -> None:
        """Analyze the config directory and open the tabs of the last session (in the background)."""
        self._config.start()

    def shutdown(self) -> None:
        """The window closed: the shell and the parts end, then watching stops and the connections close. Once only."""
        if self._shut_down:
            return
        self._shut_down = True
        self._shell.shutdown()
        # watching stops before the last state file is written into the config directory: a
        # write while the watcher stops is an event its thread reads after it was told to stop, which watchdog logs as
        # an error
        self._config.stop()
        if self.state_file is not None:
            self.state_file.stop()
        self._status_bar.stop()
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
    def codeFont(self) -> CodeFont:
        """The size of the font of the code views, shared by them."""
        return self._code_font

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

    @pyqtProperty(QObject, constant=True)
    def shell(self) -> Shell:
        """The menus' commands, the focus of the parts, closing the window (`window/shell.py`)."""
        return self._shell

    @pyqtProperty(QObject, constant=True)
    def statusBar(self) -> StatusBar:
        return self._status_bar

    @pyqtProperty(QObject, constant=True)
    def draftActions(self) -> DraftActions:
        """Save, Revert, Deploy and the problems of the last deployment (`window/draft_actions.py`)."""
        return self._draft_actions

    # -- the parts (stubs until Phase 2) ---------------------------------------------------------------------------

    @pyqtProperty(QObject, constant=True)
    def preview(self) -> PreviewBackend:
        return self._preview

    @pyqtProperty(QObject, constant=True)
    def properties(self) -> PropertiesBackend:
        return self._properties

    @pyqtProperty(QObject, constant=True)
    def code(self) -> CodeBackend:
        return self._code

    @pyqtProperty(QObject, constant=True)
    def files(self) -> FilesBackend:
        return self._files

    @pyqtProperty(QObject, constant=True)
    def devices(self) -> DevicesBackend:
        return self._devices

    @pyqtProperty(QObject, constant=True)
    def liveDevice(self) -> LiveDeviceBackend:
        return self._live_device

    @pyqtProperty(QObject, constant=True)
    def logs(self) -> LogsBackend:
        return self._logs


class QmlError(RuntimeError):
    """QML that doesn't load: a mistake of ours, raised at once (tests fail on it)."""


def load_window(app: QObject, engine: QQmlApplicationEngine, name: str = "Main", property: str = "app") -> QQuickWindow:
    """
    Loads the window (`Ohcm.Window/Main.qml`) for `app` into `engine`; raises `QmlError` for QML that fails. `name`: another
    window of the module, which gets `app` as its `property` (the start screen).
    """
    problems: list[str] = []
    # only while it loads: later warnings go to the log (`qtlog`), not into a list that grows as long as the window runs
    listening = engine.warnings.connect(lambda warnings: problems.extend(warning.toString() for warning in warnings))
    engine.setInitialProperties({property: app})
    engine.loadFromModule(WINDOW_MODULE, name)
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
    if not sip.isdeleted(app):
        # what the shell does when the window closes (its size, the parts), while the window is still there
        app.shell.shutdown()
    if not sip.isdeleted(engine):
        for root in engine.rootObjects():
            if isinstance(root, QQuickWindow):
                root.close()
        sip.delete(engine)
    if not sip.isdeleted(app):
        app.shutdown()
        sip.delete(app)


def run_quick(
    qapp: QApplication,
    launcher: "Launcher",
    choice: "StartChoice",
    shown: Optional[Callable[[], None]] = None,
) -> int:
    """
    Shows the window of `choice` until it is closed, in `qapp` (made by `cli/gui.py`, with the asyncio loop of
    `async_bridge` running). The first frame of the first window calls `shown` (it ends the splash screen).
    """
    from openhasp_config_manager.gui.quick import errors, qtlog

    errors.install()
    qtlog.install()
    with step("Building the window"):
        launcher.begin(choice)
    mark("the window")
    if shown is not None and launcher.window is not None:
        when_drawn(launcher.window, shown)
    code = qapp.exec()
    launcher.close()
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

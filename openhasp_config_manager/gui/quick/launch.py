"""
Which window shows (`Launcher`): the window of a config directory (`App`, `Main.qml`), or the start screen without one
(`StartScreen`, `Start.qml`). What opens at the start is decided by `gui/domain/config_dirs.py`. Opening another config
directory (the start screen, *File > Open config directory…*, `app.config.switch_to`) replaces the window: its `App`
ends with its tabs, connections and Live preview, and a new one loads the other directory with its own UI session.
Every directory opened is remembered for the next start (`RecentConfigDirs`).
"""

import logging
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any, List, Optional

from PyQt6 import sip
from PyQt6.QtCore import QObject, QSettings, QTimer, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQml import QQmlApplicationEngine
from PyQt6.QtQuick import QQuickWindow

from openhasp_config_manager.gui.domain.config_dirs import StartChoice, config_dir_problem
from openhasp_config_manager.gui.qtcore.recent_config_dirs import RecentConfigDirs
from openhasp_config_manager.gui.quick.app import App, Dependencies, close_window, load_window
from openhasp_config_manager.gui.quick.engine import make_engine
from openhasp_config_manager.gui.quick.window.dialogs import Asker, Dialogs

log = logging.getLogger(__name__)


class StartScreen(QObject):
    """The start screen: the directories opened recently (those that still are config directories), and opening one."""

    problemChanged = pyqtSignal()
    # (Path): a config directory was chosen
    openRequested = pyqtSignal(object)

    def __init__(self, recent: List[str], problem: str, asker: Asker, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._recent = recent
        self._problem = problem
        self._asker = asker

    @pyqtProperty("QVariantList", constant=True)
    def recent(self) -> List[dict]:
        """`{path, text}`: the text shows the name of the folder first (a long path is cut at its end)."""
        return [{"path": path, "text": f"{Path(path).name} – {Path(path).parent}"} for path in self._recent]

    @pyqtProperty(str, notify=problemChanged)
    def problem(self) -> str:
        """Why the directory of the command line, the last one or the one chosen can't be opened, "" for nothing."""
        return self._problem

    @pyqtSlot()
    def browse(self):
        """Open config directory…: the folder dialog."""
        chosen = self._asker.choose_directory("Open config directory")
        if chosen is not None:
            self.open(chosen)

    @pyqtSlot(str)
    def open(self, path: str):
        problem = config_dir_problem(Path(path))
        if problem:
            self._problem = problem
            self.problemChanged.emit()
            return
        self.openRequested.emit(Path(path))


OpenDeps = Callable[[Path, bool], Dependencies]
"""The dependencies of the window of a config directory (`path`, whether it came from the command line)."""


class Launcher(QObject):
    """See the module. `begin` shows the first window; `close` ends the last one."""

    def __init__(
        self,
        open_deps: OpenDeps,
        settings: Optional[QSettings] = None,
        asker: Optional[Asker] = None,
        new_engine: Callable[[], QQmlApplicationEngine] = make_engine,
        opened: Optional[Callable[[QQuickWindow], None]] = None,
    ):
        """
        :param asker: chooses the folder of the start screen (tests: a `FakeDialogs`); the window of a directory has
                      the one of its `Dependencies`
        :param opened: gets every window that shows (the first one ends the splash screen)
        """
        super().__init__()
        self._open_deps = open_deps
        self.recent = RecentConfigDirs(settings if settings is not None else QSettings())
        self._asker = asker
        self._new_engine = new_engine
        self._opened = opened
        self.app: Optional[App] = None
        """The backends of the window of the config directory, None while the start screen shows."""
        self.start_screen: Optional[StartScreen] = None
        self.engine: Optional[QQmlApplicationEngine] = None
        self.window: Optional[QQuickWindow] = None

    def begin(self, choice: StartChoice):
        if choice.path is None:
            self.show_start(choice.problem)
        else:
            self.open(choice.path, choice.from_command_line)

    def open(self, path: Path, from_command_line: bool = False):
        """Shows the window of the config directory `path` instead of the one that shows."""
        self._replace()
        self.recent.remember(path)
        opened = str(path.resolve())
        deps = replace(
            self._open_deps(path, from_command_line),
            recent_dirs=tuple(entry for entry in self.recent.openable() if entry != opened),
        )
        self.app = App(deps)
        self.app.config.switchRequested.connect(self._open_later)
        self.app.start()
        self.engine = self._new_engine()
        self.window = load_window(self.app, self.engine)
        self._shown()

    def show_start(self, problem: str = ""):
        """Shows the start screen instead of the window that shows."""
        self._replace()
        asker = self._asker if self._asker is not None else Dialogs()
        self.start_screen = StartScreen(self.recent.openable(), problem, asker)
        self.start_screen.openRequested.connect(self._open_later)
        self.engine = self._new_engine()
        self.window = load_window(self.start_screen, self.engine, "Start", "start")
        self._shown()

    def quit_discarding_drafts(self):
        """Close without asking about unsaved drafts (SIGINT, SIGTERM)."""
        if self.app is not None:
            self.app.shell.quit_discarding_drafts()
        elif self.window is not None:
            self.window.close()

    def close(self):
        """Ends the window that shows (after the event loop ended)."""
        engine, app, screen = self.engine, self.app, self.start_screen
        self.engine = self.window = self.app = self.start_screen = None
        if app is not None:
            close_window(engine, app)
        elif engine is not None and not sip.isdeleted(engine):
            sip.delete(engine)
        if screen is not None and not sip.isdeleted(screen):
            sip.delete(screen)

    def _open_later(self, path: Any):
        # not in the signal of the window that goes: its backends are deleted
        QTimer.singleShot(0, lambda: self.open(Path(path)))

    def _replace(self):
        """The window that shows closes without the application quitting (the next one comes)."""
        if self.engine is None:
            return
        application = QGuiApplication.instance()
        assert application is not None
        quits = application.quitOnLastWindowClosed()
        application.setQuitOnLastWindowClosed(False)
        try:
            self.close()
        finally:
            application.setQuitOnLastWindowClosed(quits)

    def _shown(self):
        if self._opened is not None and self.window is not None:
            self._opened(self.window)

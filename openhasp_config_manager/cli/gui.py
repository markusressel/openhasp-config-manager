import asyncio
import os
import signal
import sys
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Optional

from PyQt6.QtCore import QEvent, QObject, QTimer
from PyQt6.QtWidgets import QApplication, QWidget

from openhasp_config_manager.gui.qtcore.async_bridge import setup_global_async_loop, get_global_async_loop
from openhasp_config_manager.gui.qtcore.garbage_collection import MainThreadGarbageCollector
from openhasp_config_manager.gui.splash import Start, mark, step

if TYPE_CHECKING:
    # imported in c_gui(), after the QApplication exists
    from openhasp_config_manager.gui.qt.window.main import MainWindow

ICON = Path(__file__).parent.parent / "gui" / "icon.svg"
"""The icon of the windows: a copy of `docs/images/icon.svg` in the package (a test keeps them the same)."""

GUI_VARIABLE = "OHCM_GUI"
"""`OHCM_GUI=quick` starts the window in Qt Quick (`gui/quick`, being built: docs/qt-quick-migration.md)."""


def wants_quick(environ=os.environ) -> bool:
    return environ.get(GUI_VARIABLE) == "quick"


def c_gui(config_dir: Path, output_dir: Path, start: Optional[Start] = None):
    """
    Runs the GUI. Each part of its start is a `step` (the splash screen shows a slow one, the log names it); the first
    paint of the window ends the `start` (its splash screen).
    """
    quick = wants_quick()
    if quick:
        from openhasp_config_manager.gui.quick.engine import cache_qml_in_memory

        cache_qml_in_memory()
    with step("Starting Qt"):
        app = QApplication(sys.argv)
        MainThreadGarbageCollector(app)
        set_window_icon(app)

    if quick:
        _start_async_loop()
        sys.exit(_run_quick(app, config_dir, output_dir, start))

    with step("Applying the theme"):
        from openhasp_config_manager.gui.qt.window.main import create_application_settings
        from openhasp_config_manager.gui.qt.theme import apply_theme, load_theme_mode

        create_application_settings()
        apply_theme(load_theme_mode())

    # 1. Start a background thread to host the asyncio loop
    _start_async_loop()

    # 2. Setup UI
    with step("Loading the modules of the window"):
        from openhasp_config_manager.cli.common import _create_config_manager
        from openhasp_config_manager.gui.qt.window.main import MainWindow
    mark("Qt and the modules of the window")

    with step("Reading the config directory"):
        config_manager = _create_config_manager(config_dir, output_dir)
    with step("Building the window"):
        window = MainWindow(config_manager)
    mark("the window")
    if start is not None:
        _when_painted(window, start.shown)
    window.show()
    _quit_on_signals(app, window.quit_discarding_drafts)
    install_exception_hook(window)

    # 3. Standard Qt Execution (No qasync!)
    sys.exit(app.exec())


def set_window_icon(app: QApplication) -> None:
    """Every window of the application (the widget one and the one in Qt Quick, its dialogs) gets the icon of the app."""
    from PyQt6.QtGui import QIcon

    app.setWindowIcon(QIcon(str(ICON)))


def _start_async_loop() -> None:
    """The asyncio loop of `async_bridge` (device communication, long work), in a thread of its own."""
    setup_global_async_loop(asyncio.new_event_loop())

    def run_loop(loop):
        asyncio.set_event_loop(loop)
        loop.run_forever()

    thread = threading.Thread(target=run_loop, args=(get_global_async_loop(),), daemon=True)
    thread.start()


def _run_quick(app: QApplication, config_dir: Path, output_dir: Path, start: Optional[Start]) -> int:
    """The window in Qt Quick (`OHCM_GUI=quick`); its first frame ends the `start`."""
    with step("Loading the modules of the window"):
        from openhasp_config_manager.cli.common import _create_config_manager
        from openhasp_config_manager.gui.quick.app import Dependencies, name_application, run_quick
    name_application()
    mark("Qt and the modules of the window")
    with step("Reading the config directory"):
        config_manager = _create_config_manager(config_dir, output_dir)
    return run_quick(
        app,
        Dependencies(config_manager),
        start.shown if start is not None else None,
        # Ctrl+C and SIGTERM close the window without asking: unsaved drafts are discarded (and logged)
        prepared=lambda quick: _quit_on_signals(app, quick.shell.quit_discarding_drafts),
    )


def _when_painted(window: QWidget, painted: Callable[[], None]) -> None:
    """
    Calls `painted` once `window` painted for the first time: once it shows, not when it is created or shown (that is
    before Qt drew anything). Called after the paint event, so the frame is on the screen.
    """

    class FirstPaint(QObject):
        def eventFilter(self, watched: QObject, event: QEvent) -> bool:
            if watched is window and event.type() == QEvent.Type.Paint:
                window.removeEventFilter(self)
                self.deleteLater()
                QTimer.singleShot(0, painted)
            return False

    window.installEventFilter(FirstPaint(window))


def install_exception_hook(window: "MainWindow"):
    """
    An exception in a slot would abort the whole app (PyQt6 does that when `sys.excepthook` is the default), and with it the
    drafts that are not saved. Print it with its traceback and show it in the status bar instead.
    """
    previous = sys.excepthook

    def _hook(exc_type, exc_value, exc_traceback):
        previous(exc_type, exc_value, exc_traceback)
        window.status.failed.emit("Unexpected error (see the console)", f"{exc_type.__name__}: {exc_value}")

    sys.excepthook = _hook


def _quit_on_signals(app: QApplication, before_quit: Callable[[], None]):
    """
    Quit on SIGINT (Ctrl+C) and SIGTERM, after `before_quit` (the widget window closes, which saves its state and stops
    the plate connection).
    """

    def _handle(_signum, _frame):
        # no dialogs from a signal handler: unsaved drafts are discarded (and logged)
        before_quit()
        app.quit()

    signal.signal(signal.SIGINT, _handle)
    signal.signal(signal.SIGTERM, _handle)

    # Python runs signal handlers only between Python bytecodes, but Qt's event loop runs in C++: without Python code
    # running, a signal waits until the next event that happens to call into Python. This timer wakes it up regularly.
    timer = QTimer(app)
    timer.timeout.connect(lambda: None)
    timer.start(200)

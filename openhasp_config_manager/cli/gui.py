import asyncio
import signal
import sys
import threading
from pathlib import Path
from typing import Callable, Optional

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from openhasp_config_manager.gui.qtcore.async_bridge import setup_global_async_loop, get_global_async_loop
from openhasp_config_manager.gui.qtcore.garbage_collection import MainThreadGarbageCollector
from openhasp_config_manager.gui.splash import Start, mark, step

ICON = Path(__file__).parent.parent / "gui" / "icon.svg"
"""The icon of the windows: a copy of `docs/images/icon.svg` in the package (a test keeps them the same)."""


def c_gui(config_dir: Optional[Path], output_dir: Optional[Path], start: Optional[Start] = None):
    """
    Runs the GUI. Without `config_dir` it opens `./openhasp-configs`, else the directory used last, else the start screen
    (`gui/domain/config_dirs.py`); without `output_dir` the output goes where `config_dirs.output_dir` says. Each part of its start is a `step` (the splash screen shows a slow one, the log names it); the first
    paint of the window ends the `start` (its splash screen).
    """
    from openhasp_config_manager.gui.quick.engine import cache_qml_in_memory

    cache_qml_in_memory()
    with step("Starting Qt"):
        app = QApplication(sys.argv)
        MainThreadGarbageCollector(app)
        set_window_icon(app)
    _start_async_loop()
    sys.exit(_run_quick(app, config_dir, output_dir, start))


def set_window_icon(app: QApplication) -> None:
    """Every window of the application (and its dialogs) gets the icon of the app."""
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


def _run_quick(app: QApplication, config_dir: Optional[Path], output_dir: Optional[Path], start: Optional[Start]) -> int:
    """The window (Qt Quick, `gui/quick`); its first frame ends the `start`."""
    with step("Loading the modules of the window"):
        from openhasp_config_manager.cli.common import _create_config_manager
        from openhasp_config_manager.gui.domain import config_dirs
        from openhasp_config_manager.gui.quick.app import Dependencies, name_application, run_quick
        from openhasp_config_manager.gui.quick.launch import Launcher
    name_application()
    mark("Qt and the modules of the window")

    def open_deps(path: Path, from_command_line: bool) -> Dependencies:
        output = config_dirs.output_dir(path, output_dir, from_command_line)
        return Dependencies(_create_config_manager(path, output))

    launcher = Launcher(open_deps)
    choice = config_dirs.choose_start(config_dir, Path.cwd(), launcher.recent.paths())
    # Ctrl+C and SIGTERM close the window without asking: unsaved drafts are discarded (and logged)
    _quit_on_signals(app, launcher.quit_discarding_drafts)
    return run_quick(app, launcher, choice, start.shown if start is not None else None)


def _quit_on_signals(app: QApplication, before_quit: Callable[[], None]):
    """
    Quit on SIGINT (Ctrl+C) and SIGTERM, after `before_quit` (the window closes, which saves its state and stops the
    plate connections).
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

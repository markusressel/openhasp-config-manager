"""
The window in Qt Quick, offscreen with Qt's software renderer, with QSettings and the runtime directory in a temporary
directory. `make_ui(**deps)` makes a window (`Ui`), `make_qml(source)` a window of a piece of QML; both fail the test on
any warning of QML.
"""

import asyncio
import importlib.util
import os
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, Optional

import pytest

if importlib.util.find_spec("PyQt6") is None:
    # the gui extra is not installed: nothing here can run
    collect_ignore_glob = ["*"]

MakeUi = Callable[..., Any]
_software_set = False

# Qt would keep the QML it compiled in ~/.cache of the test's application name, and load it again from there
os.environ["QML_DISABLE_DISK_CACHE"] = "1"


@pytest.fixture(autouse=True)
def software(qapp) -> None:
    """Qt's software renderer: no GPU in the tests, and the same pixels everywhere."""
    from PyQt6.QtQuick import QQuickWindow, QSGRendererInterface

    global _software_set
    # Qt takes it before the first window only, and says so for every later call
    if not _software_set:
        QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.Software)
        _software_set = True


@pytest.fixture(autouse=True)
def isolated(qapp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """QSettings, the config home and the runtime directory in the temporary directory, never the user's."""
    from PyQt6.QtCore import QCoreApplication, QSettings

    QCoreApplication.setOrganizationName("openhasp-config-manager-test")
    QCoreApplication.setApplicationName("openhasp-config-manager-test")
    QSettings.setPath(QSettings.Format.NativeFormat, QSettings.Scope.UserScope, str(tmp_path / "settings"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "runtime"))


@pytest.fixture(autouse=True)
def no_motion(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every change happens at once: the durations of `Theme` are 0. A test of motion turns it on."""
    from openhasp_config_manager.gui.domain.tokens import Motion

    monkeypatch.setattr(Motion, "enabled", False)


@pytest.fixture(autouse=True)
def no_popups(qapp) -> Iterator[None]:
    """
    Fails a test in which a popup window shows: it grabs the keyboard and the mouse (on X11 the whole display). Popups
    of QML stay items of the window (`popupType: Popup.Item`). Every window that shows is checked as it shows: a test
    closes its popups before it ends.
    """
    from PyQt6.QtCore import QEvent, QObject, Qt
    from PyQt6.QtGui import QWindow

    popups: list[str] = []
    kinds = (Qt.WindowType.Popup, Qt.WindowType.ToolTip)

    class Watcher(QObject):
        def eventFilter(self, watched: QObject | None, event: QEvent | None) -> bool:
            if (
                event is not None
                and event.type() == QEvent.Type.Show
                and isinstance(watched, QWindow)
                and watched.type() in kinds
            ):
                popups.append(watched.objectName() or type(watched).__name__)
            return False

    watcher = Watcher()
    qapp.installEventFilter(watcher)
    yield
    qapp.removeEventFilter(watcher)
    assert popups == [], f"popup windows showed: {popups}"


@pytest.fixture(autouse=True)
def python_errors(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """
    Fails a test in which Python code that Qt called raised: a slot, a backend's method, the icon provider (an icon name
    that is no icon). With Python's own `sys.excepthook` PyQt aborts the process there, and with it the whole test run.
    """
    import sys
    import traceback

    raised: list[str] = []
    monkeypatch.setattr(sys, "excepthook", lambda *error: raised.append("".join(traceback.format_exception(*error))))
    yield
    assert not raised, "Python raised while Qt called it:\n" + "\n".join(raised)


@pytest.fixture
def qml_mistakes() -> Iterator[list[str]]:
    """
    The warnings of QML while the test ran. A mistake in a binding or a handler (a name that is not there, a property of
    undefined, a binding loop) is only a warning to QML: the item shows nothing and the test may still pass, so every
    warning fails the test.
    """
    mistakes: list[str] = []
    yield mistakes
    assert not mistakes, "QML warned while the test ran:\n" + "\n".join(dict.fromkeys(mistakes))


def _show(window, mistakes: list[str], engine) -> None:
    engine.warnings.connect(lambda warnings: mistakes.extend(warning.toString() for warning in warnings))
    window.resize(1000, 700)
    window.show()


@pytest.fixture
def make_ui(qapp, qml_mistakes: list[str]) -> Iterator[MakeUi]:
    """Makes the window of the app: `make_ui(mode=ThemeMode.LIGHT, config_manager=..., extra=...)`."""
    from PyQt6.QtCore import QCoreApplication, QEvent
    from PyQt6.QtGui import QGuiApplication

    from openhasp_config_manager.gui.domain.tokens import ThemeMode
    from openhasp_config_manager.gui.qtcore.ui_session_store import UiSessionStore
    from openhasp_config_manager.gui.quick.app import App, Dependencies, close_window, load_window
    from openhasp_config_manager.gui.quick.shared.config import at_once
    from openhasp_config_manager.gui.quick.engine import make_engine
    from openhasp_config_manager.gui.quick.theme import Theme
    from tests import TestBase
    from tests.gui.quick.support.dialogs import FakeDialogs
    from tests.gui.quick.ui import Ui
    from tests.helpers import create_config_manager

    made: list[Ui] = []

    def make(mode: Optional[ThemeMode] = ThemeMode.DARK, **deps: Any) -> Ui:
        """
        The devices load at once, nothing is watched, a `FakeDialogs` answers, the UI session is in memory (unless given);
        `mode=None` takes the theme of the settings, as the app does.
        """
        config_manager = deps.pop("config_manager", None) or create_config_manager(TestBase.cfg_root)
        deps.setdefault("dialogs", FakeDialogs())
        deps.setdefault("watch", False)
        deps.setdefault("background", at_once)
        deps.setdefault("state_file", False)
        if "settings" not in deps:
            deps.setdefault("ui_session", UiSessionStore.in_memory())
        app = App(Dependencies(config_manager, **deps))
        app.start()
        engine = make_engine(Theme(mode))
        window = load_window(app, engine)
        _show(window, qml_mistakes, engine)
        ui = Ui(app, engine, window)
        made.append(ui)
        ui.wait_until(window.isExposed)
        ui.settle()
        return ui

    yield make
    for ui in made:
        # what the backends sent (Live preview, a deployment) ends and calls back before they go
        _drain_async_loop()
        # the QML goes before the backends it binds to (as in `run_quick`)
        close_window(ui.engine, ui.app)
    _drain_async_loop()
    QGuiApplication.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def _drain_async_loop() -> None:
    """Lets the background asyncio loop of a test (`async_loop`) finish what runs, and Qt take its callbacks."""
    from PyQt6.QtCore import QCoreApplication

    from openhasp_config_manager.gui.qtcore import async_bridge

    loop = async_bridge._GLOBAL_ASYNC_LOOP
    if loop is not None and loop.is_running():
        asyncio.run_coroutine_threadsafe(asyncio.sleep(0.05), loop).result(timeout=5)
    QCoreApplication.processEvents()


@pytest.fixture
def make_qml(qapp, qml_mistakes: list[str]) -> Iterator[MakeUi]:
    """Makes a window of a piece of QML (its root a `Window`) in an engine of ours: `make_qml(source, mode=...)`."""
    from PyQt6 import sip
    from PyQt6.QtCore import QCoreApplication, QEvent, QUrl
    from PyQt6.QtGui import QGuiApplication
    from PyQt6.QtQml import QQmlComponent
    from PyQt6.QtQuick import QQuickWindow

    from openhasp_config_manager.gui.domain.tokens import ThemeMode
    from openhasp_config_manager.gui.quick.engine import make_engine
    from openhasp_config_manager.gui.quick.theme import Theme
    from tests.gui.quick.ui import Ui

    made: list[Any] = []

    def make(source: str, mode: ThemeMode = ThemeMode.DARK) -> Ui:
        engine = make_engine(Theme(mode))
        engine.warnings.connect(lambda warnings: qml_mistakes.extend(warning.toString() for warning in warnings))
        component = QQmlComponent(engine)
        component.setData(source.encode(), QUrl("file:///test.qml"))
        window = component.create()
        assert isinstance(window, QQuickWindow), [error.toString() for error in component.errors()]
        made.append((engine, component, window))
        window.show()
        ui = Ui(None, engine, window)
        ui.wait_until(window.isExposed)
        ui.settle()
        return ui

    yield make
    for engine, component, window in made:
        window.close()
        sip.delete(window)
        sip.delete(component)
        sip.delete(engine)
    QGuiApplication.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.fixture
def broker(monkeypatch):
    """The connections to the plates listen to it (no MQTT)."""
    from openhasp_config_manager.gui.qtcore import connection
    from tests.gui.quick.support.plates import Broker, Client

    broker = Broker()
    monkeypatch.setattr(connection, "OpenHaspClient", lambda device: Client(broker, device))
    return broker


@pytest.fixture
def sent(monkeypatch):
    """Records what is sent to the plates, per device."""
    from openhasp_config_manager.gui.quick.shared import plate_link
    from openhasp_config_manager.openhasp_client.openhasp import OpenHaspClient
    from tests.gui.quick.support.plates import RECORDED, Plates

    plates = Plates()

    def recording(name):
        async def method(client, *args):
            plates.record(client._device.name, name, *args)

        return method

    for name in RECORDED:
        monkeypatch.setattr(OpenHaspClient, name, recording(name))
    monkeypatch.setattr(plate_link, "SEND_DELAY_SECONDS", 0)
    return plates


@pytest.fixture
def make_app(qapp, async_loop, broker, sent):
    """
    Makes the backends of the window (`App`) without a window, for a config directory: `make_app(cfg_root, **deps)`. The
    devices load at once (`at_once`), changes on disk are not watched, the dialogs are a `FakeDialogs` and the UI session
    is in memory, unless the test gives others.
    """
    from PyQt6 import sip
    from PyQt6.QtCore import QCoreApplication, QEvent

    from openhasp_config_manager.gui.qtcore.ui_session_store import UiSessionStore
    from openhasp_config_manager.gui.quick.app import App, Dependencies
    from openhasp_config_manager.gui.quick.shared.config import at_once
    from tests.gui.quick.support.dialogs import FakeDialogs
    from tests.helpers import create_config_manager

    made = []

    def make(cfg_root, **deps):
        deps.setdefault("dialogs", FakeDialogs())
        deps.setdefault("watch", False)
        deps.setdefault("background", at_once)
        deps.setdefault("state_file", False)
        if "settings" not in deps:
            deps.setdefault("ui_session", UiSessionStore.in_memory())
        app = App(Dependencies(create_config_manager(cfg_root), **deps))
        made.append(app)
        app.start()
        return app

    yield make
    for app in made:
        app.shutdown()
    # what was sent and what closing the connections scheduled ends, and calls back, before the backends go
    asyncio.run_coroutine_threadsafe(asyncio.sleep(0.05), async_loop).result(timeout=5)
    QCoreApplication.processEvents()
    for app in made:
        sip.delete(app)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

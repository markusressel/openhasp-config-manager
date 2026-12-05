"""
The window in Qt Quick, offscreen with Qt's software renderer, with QSettings and the runtime directory in a temporary
directory. `make_ui(**deps)` makes a window (`Ui`), `make_qml(source)` a window of a piece of QML; both fail the test on
any warning of QML.
"""

import importlib.util
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

if importlib.util.find_spec("PyQt6") is None:
    # the gui extra is not installed: nothing here can run
    collect_ignore_glob = ["*"]

MakeUi = Callable[..., Any]
_software_set = False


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
    of QML stay items of the window (`popupType: Popup.Item`).
    """
    yield
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QGuiApplication

    popups = [
        window.objectName() or type(window).__name__
        for window in QGuiApplication.topLevelWindows()
        if window.isVisible() and window.type() == Qt.WindowType.Popup
    ]
    assert popups == [], f"popup windows showed: {popups}"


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
    from openhasp_config_manager.gui.quick.app import App, Dependencies, close_window, load_window
    from openhasp_config_manager.gui.quick.engine import make_engine
    from openhasp_config_manager.gui.quick.theme import Theme
    from tests import TestBase
    from tests.gui.quick.ui import Ui
    from tests.helpers import create_config_manager

    made: list[Ui] = []

    def make(mode: ThemeMode = ThemeMode.DARK, **deps: Any) -> Ui:
        config_manager = deps.pop("config_manager", None) or create_config_manager(TestBase.cfg_root)
        app = App(Dependencies(config_manager, **deps))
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
        # the QML goes before the backends it binds to (as in `run_quick`)
        close_window(ui.engine, ui.app)
    QGuiApplication.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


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

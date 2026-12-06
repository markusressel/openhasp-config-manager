"""
The QML engine of the GUI: our style of the controls (`qml/OhcmStyle`, on top of Qt's Basic), our controls
(`import Ohcm.Controls`), the singleton `Theme` (`import Ohcm`) and the icons (`image://icon/<name>`).

`Theme` is a QML singleton (`qml/Ohcm/Theme.qml`) over the `Theme` of Python that each engine has as its context property
`ohcmTheme`: PyQt calls the factory of a singleton type of Python for the first engine only. `Building`
(`qml/Ohcm/Building.qml`) is the same over the context property `ohcmBuilding` (see `building.py`).
"""

import os
from collections.abc import MutableMapping
from pathlib import Path

from PyQt6.QtQml import QQmlApplicationEngine, QQmlEngine

from openhasp_config_manager.gui.quick.building import Building
from openhasp_config_manager.gui.quick.icons import PROVIDER, IconProvider
from openhasp_config_manager.gui.quick.theme import Theme

QML = Path(__file__).with_name("qml")
"""The QML of the GUI: the style, the controls and the window, each a module of its own directory."""
STYLE = "OhcmStyle"
STYLE_VARIABLE = "QT_QUICK_CONTROLS_STYLE"
"""
Qt reads the style from it when QML first imports `QtQuick.Controls`, once per process. Not `QQuickStyle.setStyle`:
PyQt6 6.12.0 has no `QtQuickControls2`.
"""
THEME = "ohcmTheme"
"""The context property of an engine with its `Theme`, which `qml/Ohcm/Theme.qml` shows to QML."""
BUILDING = "ohcmBuilding"
"""The context property of an engine with its `Building`, which `qml/Ohcm/Building.qml` shows to QML."""

QML_CACHE = "QML_DISK_CACHE_PATH"
"""Where Qt keeps the QML it compiled (by default in `~/.cache/<organization>/<application>/qmlcache`)."""
CACHE_DIR = "openhasp-config-manager"


def cache_qml_in_memory(environ: MutableMapping[str, str] = os.environ) -> None:
    """
    Qt keeps the QML it compiled in the runtime directory (a tmpfs, emptied at each boot) instead of ~/.cache. After an
    upgrade Qt writes all of it again, and on some file systems that takes seconds (xtouch-daemon measured 7 to 16 s on
    ZFS, against 0.3 s to compile it). Not where the user chose a place, or without a runtime directory.
    """
    runtime = environ.get("XDG_RUNTIME_DIR")
    if runtime and QML_CACHE not in environ:
        environ[QML_CACHE] = str(Path(runtime) / CACHE_DIR / "qmlcache")


def make_engine(theme: Theme | None = None) -> QQmlApplicationEngine:
    """An engine that knows our style, controls, theme and icons."""
    os.environ[STYLE_VARIABLE] = STYLE
    engine = QQmlApplicationEngine()
    engine.addImportPath(str(QML))
    engine.addImageProvider(PROVIDER, IconProvider())
    theme = theme if theme is not None else Theme()
    theme.setParent(engine)
    context = engine.rootContext()
    assert context is not None
    context.setContextProperty(THEME, theme)
    building = Building()
    building.setParent(engine)
    engine.setIncubationController(building.incubator)
    context.setContextProperty(BUILDING, building)
    return engine


def qml_file(module: str, name: str) -> str:
    """The URL of a QML file of one of our modules (`qml_file("Ohcm.Files", "FilesView")`), for `toolWindows.provide`."""
    path = QML.joinpath(*module.split("."), f"{name}.qml")
    if not path.is_file():
        raise FileNotFoundError(path)
    return path.as_uri()


def theme_of(engine: QQmlEngine) -> Theme:
    context = engine.rootContext()
    assert context is not None
    theme = context.contextProperty(THEME)
    assert isinstance(theme, Theme)
    return theme


def building_of(engine: QQmlEngine) -> Building:
    context = engine.rootContext()
    assert context is not None
    building = context.contextProperty(BUILDING)
    assert isinstance(building, Building)
    return building

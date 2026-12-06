"""The start screen without a config directory, and opening one from it (`gui/quick/launch.py`)."""

import os
from pathlib import Path

import pytest

from openhasp_config_manager.gui.domain.config_dirs import StartChoice
from openhasp_config_manager.gui.domain.tokens import ThemeMode
from tests.helpers import copy_test_config

SHOTS = os.environ.get("OHCM_SHOTS")


@pytest.fixture
def make_launcher(qapp, async_loop, settings, qml_mistakes):
    from openhasp_config_manager.gui.qtcore.ui_session_store import UiSessionStore
    from openhasp_config_manager.gui.quick.app import Dependencies
    from openhasp_config_manager.gui.quick.engine import make_engine
    from openhasp_config_manager.gui.quick.launch import Launcher
    from openhasp_config_manager.gui.quick.shared.config import at_once
    from openhasp_config_manager.gui.quick.theme import Theme
    from tests.gui.quick.support.dialogs import FakeDialogs
    from tests.helpers import create_config_manager

    made = []

    def make(mode: ThemeMode = ThemeMode.DARK) -> Launcher:
        def new_engine():
            engine = make_engine(Theme(mode))
            engine.warnings.connect(lambda warnings: qml_mistakes.extend(w.toString() for w in warnings))
            return engine

        def open_deps(path: Path, _from_command_line: bool) -> Dependencies:
            return Dependencies(
                create_config_manager(path),
                dialogs=FakeDialogs(),
                watch=False,
                background=at_once,
                state_file=False,
                ui_session=UiSessionStore.in_memory(),
            )

        launcher = Launcher(open_deps, settings, FakeDialogs(), new_engine)
        made.append(launcher)
        return launcher

    yield make
    for launcher in made:
        launcher.close()


def _ui(launcher):
    from tests.gui.quick.ui import Ui

    ui = Ui(launcher.app, launcher.engine, launcher.window)
    ui.wait_until(launcher.window.isExposed)
    ui.settle()
    return ui


@pytest.mark.parametrize("mode", [ThemeMode.DARK, ThemeMode.LIGHT])
def test_the_start_screen_opens_a_config_directory(make_launcher, tmp_path, mode):
    config = copy_test_config(tmp_path / "config")
    (tmp_path / "other" / "devices").mkdir(parents=True)
    launcher = make_launcher(mode)
    launcher.recent.remember(tmp_path / "other")
    launcher.recent.remember(tmp_path / "gone")
    (tmp_path / "gone").mkdir()

    # WHEN: no directory
    launcher.begin(StartChoice(None, "The config directory used last can't be opened."))
    ui = _ui(launcher)

    # THEN: the problem and the recent directories that can still be opened
    assert ui.shows("start_problem") and ui.shows("start_recent_0") and not ui.shows("start_recent_1")
    ui.grab(Path(SHOTS) / f"start_{mode}.png" if SHOTS else None)

    # WHEN: a directory is chosen
    launcher.start_screen._asker.directories = [str(config)]
    assert ui.shows("start_open")
    launcher.start_screen.browse()

    # THEN: its window loads its devices, and it is remembered first
    ui.wait_until(lambda: launcher.app is not None)
    ui = _ui(launcher)
    assert launcher.app.config.deviceNames
    assert launcher.recent.paths()[0] == str(config.resolve())
    assert launcher.app.deps.recent_dirs == (str((tmp_path / "other").resolve()),)

    # WHEN: File > Open recent switches to another directory
    first = launcher.app
    launcher.app.commands.trigger("recent.0")

    # THEN: a new window of the other directory
    ui.wait_until(lambda: launcher.app is not first and launcher.app is not None)
    assert launcher.app.configDir == str((tmp_path / "other").resolve())
    assert launcher.window.isVisible()

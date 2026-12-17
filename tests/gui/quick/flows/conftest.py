"""
Flows across the parts of the window in Qt Quick (Phase 3 of `docs/development/qt-quick-migration.md`): the whole window, driven
by real input through `Ui`, on a copy of the test config with two devices and a shared part (`two_devices`).
"""

import os
from pathlib import Path

import pytest

from tests.gui.quick.shared.part_tabs_test import two_devices
from tests.helpers import TEST_DEVICE, create_config_manager

SHOTS = os.environ.get("OHCM_SHOTS")
"""A directory to save screenshots of the tests into, to look at them."""


def shot(name: str):
    """:return: where to save a screenshot of a test (None unless `OHCM_SHOTS` is set)"""
    return Path(SHOTS) / f"flow_{name}.png" if SHOTS else None


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    return two_devices(tmp_path)


@pytest.fixture
def make_window(async_loop, broker, sent, make_ui, cfg_root):
    """`make_window(open=TEST_DEVICE, **deps)`: the whole window on `cfg_root`, with the tab of a device open."""

    def make(open=TEST_DEVICE, **deps):
        ui = make_ui(config_manager=create_config_manager(cfg_root), **deps)
        ui.window.resize(1600, 1000)
        if open is not None:
            ui.app.tabs.openDevice(open)
            ui.wait_until(lambda: ui.app.tabs.editor.session is not None)
        ui.settle()
        return ui

    return make


@pytest.fixture
def ui(make_window):
    return make_window()

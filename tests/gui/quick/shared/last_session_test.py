"""
The device of the last session is opened again at the start, only for its own config directory and only if it is still
there. Ported from `tests/gui/main_window_test.py` (`TestSelectedDeviceIsRemembered`); the tabs of the last session are
in `part_tabs_test.py` (`TestTabsOfTheLastSession`).
"""

from pathlib import Path

import pytest

from tests import TestBase
from tests.gui.quick.shared.helpers import open_device
from tests.helpers import DEVICE_DIR, TEST_DEVICE, copy_test_config


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    return copy_test_config(tmp_path, {f"{DEVICE_DIR}/boot.cmd": "run L:/home_page.jsonl\n"})


class TestSelectedDeviceIsRemembered(TestBase):
    def test_the_device_of_the_last_session_is_selected_again(self, make_app, cfg_root, settings):
        # GIVEN
        first = make_app(cfg_root, settings=settings)
        open_device(first, TEST_DEVICE)

        # WHEN
        second = make_app(cfg_root, settings=settings)

        # THEN
        assert second.tabs.active is not None and second.tabs.active.name == TEST_DEVICE
        assert second.tabs.active.device is not None

    def test_the_device_of_a_session_without_tabs_is_selected_again(self, make_app, cfg_root, settings):
        # GIVEN: the selection of an older version (before the UI session), for this config directory
        settings.setValue("devices/selected", TEST_DEVICE)
        settings.setValue("devices/selected_config_root", str(cfg_root.resolve()))

        # WHEN
        app = make_app(cfg_root, settings=settings)

        # THEN
        assert app.tabs.active is not None and app.tabs.active.name == TEST_DEVICE

    def test_nothing_is_selected_for_another_config_directory(self, make_app, cfg_root, settings):
        # GIVEN
        settings.setValue("devices/selected", TEST_DEVICE)
        settings.setValue("devices/selected_config_root", "/some/other/configs")

        # WHEN
        app = make_app(cfg_root, settings=settings)

        # THEN
        assert app.config.devices
        assert app.tabs.active is None and app.tabs.tabs == []
        assert app.tabs.message["title"] == "Select a device"

    def test_a_device_that_is_gone_is_not_selected(self, make_app, cfg_root, settings):
        # GIVEN
        settings.setValue("devices/selected", "removed_device")
        settings.setValue("devices/selected_config_root", str(cfg_root.resolve()))

        # WHEN
        app = make_app(cfg_root, settings=settings)

        # THEN
        assert app.config.devices
        assert app.tabs.active is None and app.tabs.tabs == []

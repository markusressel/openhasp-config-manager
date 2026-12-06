"""
The Live device view (`app.liveDevice`): screenshots of the plate of the active tab and its controls (with a fake plate).
Ported from `tests/gui/live_device_test.py`; when to take a screenshot is `tests/gui/live_screen_test.py` (Qt-free).
"""

import pytest

from openhasp_config_manager.gui.domain.live_screen import ScreenChange
from openhasp_config_manager.gui.domain.tokens import ThemeMode
from openhasp_config_manager.gui.quick.devices.live_device import INTERVAL_SETTINGS_KEY, VIEW
from openhasp_config_manager.gui.quick.devices.screen_image import fitted
from tests.gui.helpers import wait_until
from tests.gui.quick.devices.conftest import OTHER_DEVICE, Clock, online, shot
from tests.gui.quick.shared.helpers import open_device
from tests.helpers import TEST_DEVICE


@pytest.fixture
def live(app):
    """The Live device backend with a clock of the test, the test device open and online."""
    live = app.liveDevice
    live.clock = Clock()
    open_device(app, TEST_DEVICE)
    online(app, TEST_DEVICE)
    return live


def test_shows_the_plate_and_refreshes_after_a_restore(app, live, plate):
    # GIVEN: nothing while the view is closed
    live.refresh()
    assert plate.count == 0
    assert live.placeholder == "No screenshot of the plate yet."

    # WHEN: the view is shown
    app.toolWindows.setVisible(VIEW, True)

    # THEN: the first image is taken right away
    wait_until(lambda: live.hasImage)
    assert plate.count == 1
    assert live.image.width() == 480
    assert live.status == {"text": "Updated just now", "error": False, "running": False}

    # WHEN: a manual refresh
    live.refresh()

    # THEN
    wait_until(lambda: plate.count == 2 and not live.screen_of(TEST_DEVICE).scheduler.running)

    # WHEN: the plate was restored (also what a deploy reports)
    app.plates.get(TEST_DEVICE).plate_restored()

    # THEN: once the plate had time to build its pages
    assert plate.count == 2
    live.clock.now += ScreenChange.RESTORED.delay
    live.poll()
    wait_until(lambda: plate.count == 3)

    # WHEN: the view can't be seen anymore, nothing is taken
    wait_until(lambda: not live.screen_of(TEST_DEVICE).scheduler.running)
    app.toolWindows.setVisible(VIEW, False)
    assert live.screen_of(TEST_DEVICE).scheduler.paused == "hidden"
    app.plates.get(TEST_DEVICE).plate_restored()
    live.clock.now += 1000
    live.poll()
    assert plate.count == 3


def test_each_device_keeps_its_image_and_closing_drops_it(app, live, plate):
    # GIVEN
    app.toolWindows.setVisible(VIEW, True)
    wait_until(lambda: live.hasImage)

    # WHEN: another device is opened
    open_device(app, OTHER_DEVICE)

    # THEN: it has none yet (and isn't online)
    assert live.device == OTHER_DEVICE and not live.hasImage
    assert "paused" in live.status["text"]

    # WHEN: back to the first
    app.tabs.activate(app.tabs.find(TEST_DEVICE).id)

    # THEN: its image shows at once
    assert live.hasImage

    # WHEN: its tab closes
    app.tabs.close_device(TEST_DEVICE)

    # THEN
    assert live.device == OTHER_DEVICE
    assert TEST_DEVICE not in live._screens


def test_the_interval_is_remembered(app, live):
    from PyQt6.QtCore import QSettings

    live.setIntervalIndex(0)

    assert live.intervals[live.intervalIndex] == "Only after changes"
    assert int(QSettings().value(INTERVAL_SETTINGS_KEY)) == 0
    assert live.screen_of(TEST_DEVICE).scheduler.interval == 0


def test_controls_the_plate_of_the_active_tab(app, live, plate):
    # GIVEN
    changes = []
    app.plates.screenChanged.connect(lambda name, change: changes.append((name, change)))
    assert live.controlsEnabled

    # WHEN: the brightness is lowered and the page changed
    live.setBrightness(30)
    wait_until(lambda: (TEST_DEVICE, "backlight", None, 30) in plate.commands())
    live.nextPage()

    # THEN: the plate gets them, and the brightness is kept for the device (the preview darkens like its screen)
    wait_until(lambda: (TEST_DEVICE, "next") in plate.commands())
    wait_until(lambda: (TEST_DEVICE, ScreenChange.COMMAND) in changes)
    assert app.plates.screen(TEST_DEVICE) == (30, True)
    assert live.brightness == 30

    # WHEN: the screen is turned off
    live.turnOff()

    # THEN
    wait_until(lambda: (TEST_DEVICE, "backlight", False, None) in plate.commands())
    assert app.plates.screen(TEST_DEVICE) == (30, False) and not live.screenOn

    # WHEN: another device is active, then this one again
    open_device(app, OTHER_DEVICE)
    assert live.brightness == 100
    app.tabs.activate(app.tabs.find(TEST_DEVICE).id)

    # THEN: it shows what was set for the device, without sending it again
    assert live.brightness == 30
    assert [command for command in plate.commands() if command[3:] == (100,)] == []


def test_reboot_asks_first(app, live, plate):
    app.asker.answers = ["cancel", "reboot"]

    live.reboot()
    live.reboot()

    assert app.asker.titles == ["Reboot device", "Reboot device"]
    wait_until(lambda: plate.commands() == [(TEST_DEVICE, "reboot")])


def test_an_image_fits_its_place_at_whole_pixels():
    assert fitted(480, 320, 240, 400).getRect() == (0, 120, 240, 160)
    assert fitted(480, 320, 1000, 320).getRect() == (260, 0, 480, 320)
    assert fitted(480, 320, 0, 100).isNull()


@pytest.mark.parametrize("mode", [ThemeMode.DARK, ThemeMode.LIGHT])
def test_screenshot(ui, plate, mode):
    window = ui(mode=mode)
    app = window.app
    app.liveDevice.clock = Clock()
    app.devices.open(TEST_DEVICE)
    online(app, TEST_DEVICE)
    app.toolWindows.open(VIEW)
    window.wait_until(lambda: app.liveDevice.hasImage)
    window.wait_until(lambda: window.item("screenImage").isVisible())
    assert not window.grab(shot(f"live_device_{mode}.png")).isNull()

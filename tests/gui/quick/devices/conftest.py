"""
The devices part of the window in Qt Quick (the Devices, Live device and Logs views): a config directory with two devices,
plates that answer screenshots, logs without telnet, and a clock for the screenshots.
"""

import os
import threading
from pathlib import Path

import pytest

from tests.helpers import DEVICE_DIR, TEST_CFG_ROOT, TEST_DEVICE, copy_test_config, create_config_manager

OTHER_DEVICE = "other_device"

SHOTS = os.environ.get("OHCM_SHOTS")
"""A directory to save screenshots of the tests into, to look at them."""

PAGE_JSONL = '{"page": 1, "id": 1, "obj": "label", "x": 10, "y": 10, "text": "Hello"}\n'


def shot(name: str):
    """:return: where to save a screenshot of a test (None unless `OHCM_SHOTS` is set)"""
    return Path(SHOTS) / name if SHOTS else None


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    """Two devices, each with a page."""
    config = (TEST_CFG_ROOT / DEVICE_DIR / "config.json").read_text()
    files = {}
    for device in [TEST_DEVICE, OTHER_DEVICE]:
        files.update(
            {
                f"devices/{device}/config.json": config,
                f"devices/{device}/boot.cmd": "run L:/page.jsonl\n",
                f"devices/{device}/page.jsonl": PAGE_JSONL,
            }
        )
    return copy_test_config(tmp_path, files)


@pytest.fixture
def app(make_app, cfg_root):
    return make_app(cfg_root)


@pytest.fixture
def ui(async_loop, broker, sent, make_ui, cfg_root):
    """The window, with the devices of `cfg_root` (none open)."""

    def make(**deps):
        return make_ui(config_manager=create_config_manager(cfg_root), **deps)

    return make


class Clock:
    """The time of the screenshots, moved on by the test."""

    def __init__(self):
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class ScreenshotPlate:
    """Answers screenshots with an image of the size of the plate (from the background loop), and records commands."""

    def __init__(self):
        from PyQt6.QtCore import QBuffer, QIODevice
        from PyQt6.QtGui import QColor, QImage, QPainter

        image = QImage(480, 320, QImage.Format.Format_RGB32)
        image.fill(QColor("#1d3557"))
        painter = QPainter(image)
        painter.fillRect(20, 20, 200, 60, QColor("#e63946"))
        painter.fillRect(20, 100, 440, 40, QColor("#a8dadc"))
        painter.end()
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "BMP")
        self.data = bytes(buffer.data())
        self._lock = threading.Lock()
        self._count = 0
        self.sent = []

    @property
    def count(self) -> int:
        with self._lock:
            return self._count

    def client(self, device):
        plate = self
        name = device.name

        class _Client:
            async def take_screenshot(self) -> bytes:
                with plate._lock:
                    plate._count += 1
                return plate.data

            async def set_backlight(self, state=None, brightness=None):
                with plate._lock:
                    plate.sent.append((name, "backlight", state, brightness))

            async def next_page(self):
                with plate._lock:
                    plate.sent.append((name, "next"))

            async def previous_page(self):
                with plate._lock:
                    plate.sent.append((name, "previous"))

            async def set_page(self, page):
                with plate._lock:
                    plate.sent.append((name, "page", page))

            async def reboot(self):
                with plate._lock:
                    plate.sent.append((name, "reboot"))

        return _Client()

    def commands(self):
        with self._lock:
            return list(self.sent)


@pytest.fixture
def plate(monkeypatch) -> ScreenshotPlate:
    from openhasp_config_manager.gui.quick.devices import live_device

    plate = ScreenshotPlate()
    monkeypatch.setattr(live_device, "OpenHaspClient", plate.client)
    return plate


@pytest.fixture
def no_telnet(monkeypatch):
    """The log streams don't connect: what a stream receives is given to it by the test."""
    from openhasp_config_manager.gui.qtcore.log_stream import LogStreamController

    monkeypatch.setattr(LogStreamController, "_restart", _restart_without_connecting)


def _restart_without_connecting(self):
    from openhasp_config_manager.gui.domain.log_history import LogLinkState

    self._generation += 1
    self._set_state(
        LogLinkState.NO_DEVICE if self._device is None else LogLinkState.CONNECTED if self._active else LogLinkState.INACTIVE
    )


def online(app, name: str):
    """The plate of an open device is online."""
    connection = app.plates.get(name)
    connection._on_broker_changed(connection._generation, True, None)
    connection._on_lwt_received(connection._generation, "online")

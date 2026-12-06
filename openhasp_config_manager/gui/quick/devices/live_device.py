"""
The backend of the Live device view (`app.liveDevice`): the controls of the plate of the active tab (port of
`gui/qt/widgets/device_controls.py`: screen on/off, brightness, pages, reboot) and screenshots of it (port of
`gui/qt/window/live_screens.py` and `widgets/live_screen_view.py`).

The brightness and on/off are kept per device by `app.plates` (`screen`/`set_screen`), so the preview darkens like the
screen. A screenshot is taken when the `ScreenshotScheduler` (`gui/domain/live_screen.py`) of the device says so, one
per open device, kept while it has a tab so switching tabs shows the last one at once: only while the view can be seen
(`toolWindows.viewVisible`) and the plate can be reached, after `plates.screenChanged`, and on *Refresh* (a button in
the header of the view). The image goes to QML as a `QImage` for a `ScreenImage` (`screen_image.py`).
"""

import logging
import time
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Dict, List, Optional

from PyQt6.QtCore import QSettings, QTimer, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QImage

from openhasp_config_manager.gui.domain.connection import ConnectionStatus
from openhasp_config_manager.gui.domain.live_screen import (
    DEFAULT_INTERVAL,
    INTERVALS,
    ScreenChange,
    ScreenshotScheduler,
    interval_label,
    reachable,
    status_text,
)
from openhasp_config_manager.gui.qtcore.async_bridge import run_async
from openhasp_config_manager.gui.qtcore.operations import BusyState, error_text, run_busy
from openhasp_config_manager.gui.qtcore.throttle import LatestValueThrottle
from openhasp_config_manager.gui.quick.devices import screen_image  # noqa: F401 (registers `ScreenImage`)
from openhasp_config_manager.gui.quick.engine import qml_file
from openhasp_config_manager.gui.quick.part import PartBackend
from openhasp_config_manager.gui.quick.window.dialogs import CANCEL, Button
from openhasp_config_manager.gui.quick.window.tool_windows import HeaderAction
from openhasp_config_manager.openhasp_client.model.device import Device
from openhasp_config_manager.openhasp_client.openhasp import OpenHaspClient

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App

log = logging.getLogger(__name__)

VIEW = "live_device_dock"
REFRESH = "live_device.refresh"
REBOOT = "reboot"

INTERVAL_SETTINGS_KEY = "live_device/interval"
"""App-wide: how often the view takes a screenshot (seconds, 0: only after changes); the widget window's key."""


class _Screen:
    """What the view knows of the plate of one open device."""

    def __init__(self, interval: float):
        self.scheduler = ScreenshotScheduler(interval)
        self.device: Optional[Device] = None
        # the last screenshot that worked, shown again when the tab of the device is
        self.image = QImage()


class LiveDeviceBackend(PartBackend):
    """See the module."""

    name = "liveDevice"

    deviceChanged = pyqtSignal()
    controlsChanged = pyqtSignal()
    screenChanged = pyqtSignal()
    imageChanged = pyqtSignal()
    statusChanged = pyqtSignal()
    intervalChanged = pyqtSignal()

    def __init__(self, app: "App", clock: Callable[[], float] = time.monotonic):
        super().__init__(app)
        self.clock = clock
        """The time of the schedulers (tests set their own and call `poll`)."""
        self._settings = app.deps.settings or QSettings()
        value = self._settings.value(INTERVAL_SETTINGS_KEY, DEFAULT_INTERVAL)
        self._interval = int(value) if str(value).isdigit() and int(value) in INTERVALS else DEFAULT_INTERVAL
        self._screens: Dict[str, _Screen] = {}
        self._active: Optional[str] = None
        self._visible = app.toolWindows.isVisible(VIEW)
        self._status: Dict[str, Any] = _status_values("", error=False, running=False)
        self.busy = BusyState(self)
        self.busy.changed.connect(self._on_busy)
        # the device whose plate the controls send to while busy (`plates.set_sending`)
        self._sending_to: Optional[str] = None
        # dragging the slider changes the value many times per second: one command per value would flood MQTT
        self._brightness = LatestValueThrottle(self._send_brightness, interval_ms=50, parent=self)

        # wakes up when the scheduler of the active device wants the next screenshot
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.poll)
        # "updated 12 s ago" while the view is seen
        self._ticker = QTimer(self)
        self._ticker.setInterval(1000)
        self._ticker.timeout.connect(self._update_status)

        app.toolWindows.provide(VIEW, qml_file("Ohcm.Devices", "LiveDeviceView"))
        app.commands.add(REFRESH, self.refresh, enabled=lambda: app.tabs.active is not None)
        app.commands.refresh_on(app.tabs.activeChanged)
        app.toolWindows.provide_actions(VIEW, [HeaderAction(REFRESH, "refresh", "Take a screenshot of the plate now")])

        app.toolWindows.viewVisible.connect(self._on_view_visible)
        app.tabs.activeChanged.connect(lambda *_: self._on_active_changed())
        app.tabs.deviceLoaded.connect(self.set_device)
        app.tabs.tabClosed.connect(lambda _id: self._drop_closed())
        app.plates.connectionChanged.connect(self.set_connection)
        app.plates.screenChanged.connect(self.screen_changed)
        app.plates.screenStateChanged.connect(self._on_screen_state)

    # --- QML: the controls ---

    @pyqtProperty(str, notify=deviceChanged)
    def device(self) -> str:
        """The device of the active tab, "" without a tab."""
        return self._active or ""

    @pyqtProperty(bool, notify=controlsChanged)
    def controlsEnabled(self) -> bool:
        """Whether the controls can send: the device of the active tab is loaded, and nothing is sent by them."""
        return self._device_of_active() is not None and not self.busy.busy

    @pyqtProperty(int, notify=screenChanged)
    def brightness(self) -> int:
        """The brightness (1..100) last set for the device of the active tab."""
        return self.app.plates.screen(self._active)[0] if self._active else 100

    @pyqtProperty(bool, notify=screenChanged)
    def screenOn(self) -> bool:
        return self.app.plates.screen(self._active)[1] if self._active else True

    @pyqtSlot(int)
    def setBrightness(self, value: int):
        """The slider moved: the preview darkens at once, the plate gets the latest value at most every 50 ms."""
        if self._device_of_active() is None:
            return
        value = max(1, min(100, int(value)))
        self.app.plates.set_screen(self._active, value, True)
        self._brightness.push(value)

    @pyqtSlot()
    def turnOn(self):
        self._set_backlight(True, "Turning the screen on")

    @pyqtSlot()
    def turnOff(self):
        self._set_backlight(False, "Turning the screen off")

    @pyqtSlot()
    def previousPage(self):
        self._page_command(lambda client: client.previous_page(), "Switching to the previous page")

    @pyqtSlot()
    def homePage(self):
        self._page_command(lambda client: client.set_page(1), "Switching to the home page")

    @pyqtSlot()
    def nextPage(self):
        self._page_command(lambda client: client.next_page(), "Switching to the next page")

    @pyqtSlot()
    def reboot(self):
        """Reboot the plate of the active tab (asks first)."""
        if self._active is not None:
            self.reboot_device(self._active)

    # --- QML: the screenshots ---

    @pyqtProperty(QImage, notify=imageChanged)
    def image(self) -> QImage:
        """The last screenshot of the plate of the active tab (null without one)."""
        screen = self._active_screen
        return QImage() if screen is None else screen.image

    @pyqtProperty(bool, notify=imageChanged)
    def hasImage(self) -> bool:
        return not self.image.isNull()

    @pyqtProperty(str, notify=deviceChanged)
    def placeholder(self) -> str:
        """What the view says without an image."""
        return "Open a device to see its plate." if self._active is None else "No screenshot of the plate yet."

    @pyqtProperty("QVariantMap", notify=statusChanged)
    def status(self) -> Dict[str, Any]:
        """`{text, error, running}`: when the image was taken, why there is none, or that one is taken now."""
        return dict(self._status)

    @pyqtProperty("QVariantList", constant=True)
    def intervals(self) -> List[str]:
        """The texts of the intervals offered (`INTERVALS`), for the combo box."""
        return [interval_label(seconds) for seconds in INTERVALS]

    @pyqtProperty(int, notify=intervalChanged)
    def intervalIndex(self) -> int:
        return INTERVALS.index(self._interval)

    @pyqtSlot(int)
    def setIntervalIndex(self, index: int):
        self.set_interval(INTERVALS[index])

    @pyqtSlot()
    def refresh(self):
        """The user asks for a screenshot of the plate of the active tab."""
        screen = self._active_screen
        if screen is not None:
            screen.scheduler.refresh()
            self.poll()

    # --- Python ---

    def screen_of(self, name: str) -> _Screen:
        screen = self._screens.get(name)
        if screen is None:
            screen = self._screens[name] = _Screen(self._interval)
        return screen

    def set_device(self, name: str, device: Device):
        """The device of an open tab was loaded (again)."""
        self.screen_of(name).device = device
        if name == self._active:
            self.controlsChanged.emit()
        self.poll()

    def set_connection(self, name: str, status: ConnectionStatus):
        if self.app.tabs.of_device(name):
            self.screen_of(name).scheduler.set_reachable(reachable(status.link), self.clock())
            if name == self._active:
                self.poll()

    def screen_changed(self, name: str, change: ScreenChange):
        """The screen of the plate of an open device changed (deploy, Restore plate, Live preview, a command, ...)."""
        if name in self._screens:
            self._screens[name].scheduler.screen_changed(change, self.clock())
            if name == self._active:
                self.poll()

    def set_interval(self, seconds: int):
        """How often to take a screenshot, for every device; remembered for the next start."""
        if seconds not in INTERVALS:
            raise ValueError(f"no interval {seconds}")
        self._interval = seconds
        self._settings.setValue(INTERVAL_SETTINGS_KEY, seconds)
        for screen in self._screens.values():
            screen.scheduler.set_interval(seconds)
        self.intervalChanged.emit()
        self.poll()

    def reboot_device(self, name: str):
        """Reboot the plate of an open device, after asking."""
        device = self._loaded_device(name)
        if device is None:
            return
        answer = self.app.asker.ask(
            "Reboot device", f"Reboot {name}?", (Button(REBOOT, "Reboot", "destroy"), Button(CANCEL, "Cancel", "reject"))
        )
        # the device may be gone while the question waited
        device = self._loaded_device(name)
        if answer == REBOOT and device is not None:
            self._run(OpenHaspClient(device).reboot(), f"Rebooting ({name})")

    def poll(self):
        """
        Take a screenshot of the active plate if it is due, and wake up when the next one is. The timer calls it; tests
        call it themselves after moving their clock on.
        """
        self._timer.stop()
        screen = self._active_screen
        if screen is not None and screen.device is not None:
            if screen.scheduler.poll(self.clock()):
                self._take(self._active, screen)
            due = screen.scheduler.next_wakeup()
            if due is not None:
                self._timer.start(max(0, int((due - self.clock()) * 1000)) if due != float("-inf") else 0)
        self._update_status()

    def shutdown(self):
        self._timer.stop()
        self._ticker.stop()
        self._brightness.cancel()
        self._screens.clear()

    # --- internals ---

    @property
    def _active_screen(self) -> Optional[_Screen]:
        return None if self._active is None else self._screens.get(self._active)

    def _device_of_active(self) -> Optional[Device]:
        return None if self._active is None else self._loaded_device(self._active)

    def _loaded_device(self, name: str) -> Optional[Device]:
        """:return: the device as its open tabs loaded it, None if it has none or isn't loaded"""
        return next((tab.device for tab in self.app.tabs.of_device(name) if tab.device is not None), None)

    def _on_active_changed(self):
        tab = self.app.tabs.active
        name = None if tab is None else tab.name
        if name == self._active:
            return
        # a brightness for the previous device must not reach the new one
        self._brightness.cancel()
        previous = self._active_screen
        if previous is not None:
            previous.scheduler.set_visible(False)
        self._active = name
        if name is not None:
            screen = self.screen_of(name)
            if screen.device is None:
                screen.device = self._loaded_device(name)
            screen.scheduler.set_reachable(reachable(self.app.plates.get(name).status.link), self.clock())
        self.deviceChanged.emit()
        self.controlsChanged.emit()
        self.screenChanged.emit()
        self.imageChanged.emit()
        self._update_visible()

    def _drop_closed(self):
        """The last tab of a device was closed: its image goes away (a screenshot that runs is dropped)."""
        open_names = {tab.name for tab in self.app.tabs.tabs}
        for name in [name for name in self._screens if name not in open_names]:
            del self._screens[name]
        if self._active is not None and self._active not in open_names:
            self._on_active_changed()

    def _on_view_visible(self, name: str, visible: bool):
        if name == VIEW:
            self._visible = visible
            self._update_visible()

    def _update_visible(self):
        screen = self._active_screen
        if screen is not None:
            screen.scheduler.set_visible(self._visible)
        if self._visible and screen is not None:
            self._ticker.start()
        else:
            self._ticker.stop()
        self.poll()

    def _on_screen_state(self, name: str):
        if name == self._active:
            self.screenChanged.emit()

    def _on_busy(self, busy: bool):
        if busy:
            self._sending_to = self._active
        if self._sending_to is not None:
            self.app.plates.set_sending(self._sending_to, self, busy)
        if not busy:
            self._sending_to = None
        self.controlsChanged.emit()

    def _run(self, coro: Awaitable, description: str, on_success: Optional[Callable[[Any], None]] = None):
        run_busy(coro, busy=self.busy, status=self.app.status, description=description, on_success=on_success)

    def _set_backlight(self, on: bool, description: str):
        device = self._device_of_active()
        if device is None:
            return
        self.app.plates.set_screen(device.name, self.brightness, on)
        self._run(OpenHaspClient(device).set_backlight(state=on), f"{description} ({device.name})")

    def _page_command(self, command: Callable[[OpenHaspClient], Awaitable], description: str):
        device = self._device_of_active()
        if device is None:
            return
        name = device.name

        def __sent(_result):
            if name in self.app.plates.names:
                self.app.plates.get(name).screen_changed(ScreenChange.COMMAND)

        self._run(command(OpenHaspClient(device)), f"{description} ({name})", on_success=__sent)

    def _send_brightness(self, value: int):
        device = self._device_of_active()
        if device is None:
            return
        description = f"Setting the brightness of {device.name} to {value}"
        # not run_busy: disabling the slider would interrupt dragging it
        run_async(
            OpenHaspClient(device).set_backlight(brightness=value),
            on_error=lambda ex: self.app.status.failed.emit(description, error_text(ex)),
        )

    def _take(self, name: str, screen: _Screen):
        client = OpenHaspClient(screen.device)

        def __finished(ok: bool, result):
            if self._screens.get(name) is not screen:
                # its tab was closed meanwhile
                return
            now = self.clock()
            if ok:
                image = QImage.fromData(result)
                if image.isNull():
                    screen.scheduler.failed("the plate sent no image", now)
                else:
                    screen.image = image
                    screen.scheduler.succeeded(now)
                    if name == self._active:
                        self.imageChanged.emit()
            else:
                log.debug("Screenshot of %s failed: %s", name, result)
                screen.scheduler.failed(error_text(result), now)
            if name == self._active:
                self.poll()

        run_async(
            client.take_screenshot(),
            on_success=lambda data: __finished(True, data),
            on_error=lambda ex: __finished(False, ex),
        )

    def _update_status(self):
        screen = self._active_screen
        if screen is None:
            values = _status_values("", error=False, running=False)
        else:
            state = screen.scheduler.state()
            values = _status_values(
                status_text(state, self.clock()), error=state.error is not None and not state.running, running=state.running
            )
        if values != self._status:
            self._status = values
            self.statusChanged.emit()


def _status_values(text: str, error: bool, running: bool) -> Dict[str, Any]:
    return {"text": text, "error": error, "running": running}

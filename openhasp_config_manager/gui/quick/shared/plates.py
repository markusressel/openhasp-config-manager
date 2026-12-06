"""
The plates of the open devices (`app.plates`): one connection and one `PlateLink` per open device, shared by its tabs
(`PlateConnections`, opened with the first tab and closed with the last one), the limit of Live preview, what is sent per
device, and the screen state per device (brightness, on/off) that the preview and the device controls show.

What `MainWindow` did with the connections and links (`_create_link`, `_on_connection_changed`, `set_live_preview`,
`_update_sending`, `_update_plates`) and `DeviceControlsWidget.screen_state` are here; the parts read it.
"""

from typing import Callable, Dict, List, Optional, Set, Tuple

from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot

from openhasp_config_manager.gui.domain.connection import ConnectionStatus, LinkState, Severity
from openhasp_config_manager.gui.domain.devices import DeviceRow
from openhasp_config_manager.gui.domain.live_preview import live_preview_refusal
from openhasp_config_manager.gui.domain.live_screen import ScreenChange
from openhasp_config_manager.gui.qtcore.connection import ConnectionController, PlateConnections
from openhasp_config_manager.gui.qtcore.operations import OperationStatus
from openhasp_config_manager.gui.quick.shared.plate_link import PlateLink
from openhasp_config_manager.gui.quick.window.dialogs import Asker

DEFAULT_SCREEN = (100, True)
"""The brightness (1..100) and whether the screen is on, as far as we know, until something is set."""


TONES = {Severity.NEUTRAL: "neutral", Severity.OK: "good", Severity.WARNING: "warn", Severity.ERROR: "bad"}
"""The tone of `Theme.tone` (QML) for each severity of a connection."""


def tone_of(severity: Severity) -> str:
    return TONES[severity]


def status_values(status: ConnectionStatus) -> Dict[str, object]:
    """A connection as QML shows it: every key always there."""
    text, severity = status.summary
    return {
        "text": text,
        "severity": str(severity),
        "tone": tone_of(severity),
        "details": status.details,
        "link": str(status.link),
        "page": -1 if status.page is None else status.page,
    }


class Plates(QObject):
    """See the module."""

    # (device name, ConnectionStatus): the connection of an open device changed
    connectionChanged = pyqtSignal(str, object)
    # (device name): Live preview of a device was turned on or off
    liveChanged = pyqtSignal(str)
    # (device name, ScreenChange): the screen of the plate of an open device changed
    screenChanged = pyqtSignal(str, object)
    # (device name): its brightness or on/off was set (see `set_screen`)
    screenStateChanged = pyqtSignal(str)
    # the rows of the Devices list changed (see `rows`)
    rowsChanged = pyqtSignal()
    activeStatusChanged = pyqtSignal()

    def __init__(
        self,
        status: OperationStatus,
        dialogs: Asker,
        device_names: Callable[[], List[str]],
        parent: Optional[QObject] = None,
    ):
        """:param device_names: the devices of the config directory (for `rows`)"""
        super().__init__(parent)
        self._status = status
        self._dialogs = dialogs
        self._device_names = device_names
        self.connections = PlateConnections(self._create_link, self)
        self.connections.changed.connect(self._on_connection_changed)
        self.connections.screenChanged.connect(self.screenChanged)
        # what the status bar shows without a tab
        self.no_connection = ConnectionController(self)
        self._active: Optional[str] = None
        # per open device: what is sending to its plate now (e.g. the editors of its tabs, the device controls)
        self._sending: Dict[str, Set[int]] = {}
        # the brightness and on/off of the devices it was set for
        self._screens: Dict[str, Tuple[int, bool]] = {}

    # --- connections and links ---

    def _create_link(self, name: str) -> PlateLink:
        """What the tabs of a device do on its plate: what is sent counts for the device, also from a tab in the background."""
        link = PlateLink(self._status, self._dialogs, parent=self)
        link.pageOutOfSync.connect(lambda page: self.connections.get(name).page_out_of_sync(page))
        link.pageDeployed.connect(lambda page: self.connections.get(name).page_deployed(page))
        link.plateRestored.connect(lambda: self.connections.get(name).plate_restored())
        link.liveChanged.connect(lambda _: self._on_live_changed(name))
        link.changesSent.connect(lambda: self.connections.get(name).screen_changed(ScreenChange.LIVE_PREVIEW))
        link.set_live_guard(lambda: self.live_preview_refusal(name))
        return link

    def open(self, name: str, user: object) -> PlateLink:
        """:return: the link of a device, for one more user of its connection (e.g. a tab)"""
        self.connections.open(name, user)
        self.rowsChanged.emit()
        return self.connections.link(name)

    def close(self, name: str, user: object):
        """A user of the connection of a device is done with it: the last one closes it (and its Live preview)."""
        self.connections.close(name, user)
        if name not in self.connections.names:
            self._sending.pop(name, None)
        self.rowsChanged.emit()

    def get(self, name: str) -> ConnectionController:
        """:return: the connection of an open device"""
        return self.connections.get(name)

    def link(self, name: str) -> PlateLink:
        """:return: what the tabs of an open device do on its plate"""
        return self.connections.link(name)

    @property
    def names(self) -> List[str]:
        """The devices with an open connection."""
        return self.connections.names

    def is_live(self, name: str) -> bool:
        return name in self.connections.names and self.link(name).live

    def stop(self):
        self.connections.stop()
        self.no_connection.stop()

    def _on_connection_changed(self, name: str, status: ConnectionStatus):
        if status.link == LinkState.PLATE_OFFLINE:
            # a plate that went offline (e.g. restarted) shows its files again, not what Live preview sent
            self.link(name).forget_sent()
        self.connectionChanged.emit(name, status)
        self.rowsChanged.emit()
        if name == self._active:
            self.activeStatusChanged.emit()

    def _on_live_changed(self, name: str):
        self.liveChanged.emit(name)
        self.rowsChanged.emit()

    # --- the active tab ---

    def set_active(self, name: Optional[str]):
        """The device of the active tab (`Tabs`), None without a tab: `activeStatus` is its connection."""
        if name != self._active:
            self._active = name
            self.activeStatusChanged.emit()
            self.rowsChanged.emit()

    @property
    def active(self) -> Optional[str]:
        return self._active

    @property
    def active_connection(self) -> ConnectionController:
        """The connection to the plate of the active tab (one without a device if there is no tab)."""
        name = self._active
        return self.no_connection if name is None or name not in self.connections.names else self.get(name)

    @pyqtProperty("QVariantMap", notify=activeStatusChanged)
    def activeStatus(self) -> Dict[str, object]:
        """The connection of the active tab (see `status_values`)."""
        return status_values(self.active_connection.status)

    # --- Live preview ---

    def live_preview_refusal(self, name: str) -> Optional[str]:
        """:return: why Live preview can't be turned on for a device, None if it can"""
        others = {other for other in self.connections.names if other != name and self.link(other).live}
        return live_preview_refusal(name, sorted(others))

    @pyqtSlot(str, bool)
    def setLive(self, name: str, on: bool):
        """Turn Live preview of an open device on or off (e.g. in the Devices list), as its action does."""
        if name in self.connections.names:
            self.link(name).setLive(on)
        # also if it was refused, or the device isn't loaded yet: the list shows how it is
        self.rowsChanged.emit()

    @pyqtSlot(str)
    def restore(self, name: str):
        """Restore the plate of an open device (asks first)."""
        if name in self.connections.names:
            self.link(name).restorePlate()

    @pyqtSlot(str)
    def clear(self, name: str):
        """Clear the page of an open device on its plate (asks first)."""
        if name in self.connections.names:
            self.link(name).clearPage()

    # --- sending ---

    def set_sending(self, name: str, who: object, busy: bool):
        """Something (an editor, the device controls) is sending to the plate of an open device, or done with it."""
        if name not in self.connections.names:
            return
        sending = self._sending.setdefault(name, set())
        if busy:
            sending.add(id(who))
        else:
            sending.discard(id(who))
        self.get(name).set_sending(bool(sending))

    # --- screen ---

    def screen(self, name: str) -> Tuple[int, bool]:
        """:return: the brightness (1..100) last set for a device and whether its screen is on (as far as we know)"""
        return self._screens.get(name, DEFAULT_SCREEN)

    def set_screen(self, name: str, brightness: int, on: bool):
        if self._screens.get(name) != (brightness, on):
            self._screens[name] = (brightness, on)
            self.screenStateChanged.emit(name)

    # --- the Devices list ---

    def rows(self) -> List[DeviceRow]:
        """Every device of the config directory, with the plate of each open one."""
        open_names = set(self.connections.names)
        return [
            DeviceRow(device=name, connection=self.get(name).status, live=self.link(name).live)
            if name in open_names
            else DeviceRow(device=name)
            for name in sorted(self._device_names())
        ]

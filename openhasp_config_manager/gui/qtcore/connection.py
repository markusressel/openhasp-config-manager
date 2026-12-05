import logging
from typing import Dict, List, Optional, Callable, Awaitable, Protocol

from PyQt6 import QtCore

from openhasp_config_manager.gui.domain.connection import ConnectionStatus
from openhasp_config_manager.gui.domain.live_screen import ScreenChange
from openhasp_config_manager.gui.qtcore.operations import error_text
from openhasp_config_manager.gui.qtcore.async_bridge import run_async
from openhasp_config_manager.openhasp_client.model.device import Device
from openhasp_config_manager.openhasp_client.openhasp import OpenHaspClient


class PlateLink(Protocol):
    """
    What the tabs of a device do on its plate: the `PlateLink` of the widget window (`gui/qt`) or of the Qt Quick one
    (`gui/quick/shared/plate_link.py`).
    """

    def stop_live_preview(self) -> None: ...

    def set_view(self, view) -> None: ...

    def deleteLater(self) -> None: ...


LOGGER = logging.getLogger(__name__)


class ConnectionController(QtCore.QObject):
    """
    Keeps an MQTT connection to the broker of a plate and follows the plate's LWT and page topics, so the status bar, the
    tabs and the Devices panel can show whether the broker and the plate are reachable, and which page it shows. Also tracks
    whether something is being sent and which pages are out of sync after a failed send.
    """

    changed = QtCore.pyqtSignal(object)  # ConnectionStatus
    # the screen of the plate changed (ScreenChange): what was sent to it, or the page it reported
    screenChanged = QtCore.pyqtSignal(object)

    # emitted from the asyncio thread, Qt queues them to the main thread; the int is the generation of the device
    _brokerChanged = QtCore.pyqtSignal(int, bool, object)
    _lwtReceived = QtCore.pyqtSignal(int, str)
    _pageReceived = QtCore.pyqtSignal(int, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.status = ConnectionStatus()
        # incremented for every device, so events of the previous device's connection are ignored
        self._generation = 0
        self._device_name: Optional[str] = None
        self._client: Optional[OpenHaspClient] = None
        self._connection_listener: Optional[Callable[[bool, Optional[Exception]], None]] = None
        self._callbacks: List[Callable[[str, bytes], Awaitable[None]]] = []

        self._brokerChanged.connect(self._on_broker_changed)
        self._lwtReceived.connect(self._on_lwt_received)
        self._pageReceived.connect(self._on_page_received)

    def set_device(self, device: Optional[Device]):
        """
        Follow the given device. Selecting the device that is already followed (after a reload) keeps its status.
        """
        name = None if device is None else device.name
        if name == self._device_name:
            return
        self._device_name = name
        self._stop()
        self._generation += 1
        if device is None:
            self._set(ConnectionStatus())
            return

        generation = self._generation
        client = OpenHaspClient(device)

        def _on_connection(connected: bool, error: Optional[Exception]):
            self._brokerChanged.emit(generation, connected, None if error is None else error_text(error))

        async def _on_lwt(_topic: str, payload: bytes):
            self._lwtReceived.emit(generation, payload.decode("utf-8"))

        async def _on_page(_topic: str, payload: bytes):
            self._pageReceived.emit(generation, payload.decode("utf-8"))

        self._client = client
        self._connection_listener = _on_connection
        self._callbacks = [_on_lwt, _on_page]
        self._set(ConnectionStatus.connecting())

        client.add_connection_listener(_on_connection)
        run_async(client.listen_event(path="LWT", callback=_on_lwt))
        run_async(client.listen_event(path="state/page", callback=_on_page))

    @property
    def device_name(self) -> Optional[str]:
        """The name of the device that is followed, None without one."""
        return self._device_name

    def stop(self):
        self._stop()

    def _stop(self):
        if self._client is None:
            return
        self._client.remove_connection_listener(self._connection_listener)
        for callback in self._callbacks:
            run_async(self._client.cancel_callback(callback=callback))
        self._client = None
        self._connection_listener = None
        self._callbacks = []

    def set_sending(self, sending: bool):
        self._set(self.status.with_sending(sending))

    def screen_changed(self, change: ScreenChange):
        """Something changed what the plate shows (a command, Live preview, ...), e.g. for the Live device view."""
        self.screenChanged.emit(change)

    def page_out_of_sync(self, page: int):
        self._set(self.status.with_send_failed(page))

    def page_deployed(self, page: int):
        self._set(self.status.with_page_deployed(page))
        self.screen_changed(ScreenChange.PAGE_SENT)

    def plate_restored(self):
        self._set(self.status.with_plate_restored())
        self.screen_changed(ScreenChange.RESTORED)

    def _on_broker_changed(self, generation: int, connected: bool, error: Optional[str]):
        if generation == self._generation:
            self._set(self.status.with_broker(connected, error))

    def _on_lwt_received(self, generation: int, payload: str):
        if generation == self._generation:
            LOGGER.debug(f"LWT of the plate: {payload}")
            self._set(self.status.with_lwt(payload))

    def _on_page_received(self, generation: int, payload: str):
        if generation == self._generation:
            self._set(self.status.with_page(payload))
            self.screen_changed(ScreenChange.COMMAND)

    def _set(self, status: ConnectionStatus):
        if status != self.status:
            self.status = status
            self.changed.emit(status)


class PlateConnections(QtCore.QObject):
    """
    One connection per open device, shared by all tabs of the device: it is opened with the first of them and closed with the
    last one. Without a device the connection follows nothing (`ConnectionController.set_device`). Each device also has one
    `PlateLink` (Live preview, Clear page, Restore plate), shared by its tabs as well: the plate shows one page.
    """

    # (device name, ConnectionStatus): the connection of an open device changed
    changed = QtCore.pyqtSignal(str, object)
    # (device name, ScreenChange): the screen of the plate of an open device changed
    screenChanged = QtCore.pyqtSignal(str, object)

    def __init__(self, create_link: Callable[[str], PlateLink], parent: Optional[QtCore.QObject] = None):
        """:param create_link: makes the `PlateLink` of a device (by its name)"""
        super().__init__(parent)
        self._create_link = create_link
        self._connections: Dict[str, ConnectionController] = {}
        self._links: Dict[str, PlateLink] = {}
        # the tabs (or whatever else uses a connection) per device
        self._users: Dict[str, List[object]] = {}

    def open(self, name: str, user: object) -> ConnectionController:
        """:return: the connection of a device, for one more user of it (e.g. a tab)"""
        connection = self._connections.get(name)
        if connection is None:
            connection = self._connections[name] = ConnectionController(self)
            connection.changed.connect(lambda status: self.changed.emit(name, status))
            connection.screenChanged.connect(lambda change: self.screenChanged.emit(name, change))
            self._links[name] = self._create_link(name)
        users = self._users.setdefault(name, [])
        if not any(known is user for known in users):
            users.append(user)
        return connection

    def close(self, name: str, user: object):
        """A user of the connection of a device is done with it: the last one closes it."""
        users = self._users[name] = [known for known in self._users[name] if known is not user]
        if users:
            return
        del self._users[name]
        connection = self._connections.pop(name)
        connection.stop()
        connection.deleteLater()
        link = self._links.pop(name)
        link.stop_live_preview()
        link.set_view(None)
        link.deleteLater()

    def get(self, name: str) -> ConnectionController:
        """:return: the connection of an open device"""
        return self._connections[name]

    def link(self, name: str) -> PlateLink:
        """:return: what the tabs of an open device do on its plate"""
        return self._links[name]

    @property
    def names(self) -> List[str]:
        """The devices with an open connection."""
        return list(self._connections)

    def stop(self):
        for connection in self._connections.values():
            connection.stop()

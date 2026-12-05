"""
The plates of the tests of the Qt Quick window: a broker that the connections listen to (no MQTT), and a record of what is
sent to the plates, per device (both from the background loop).
"""

import asyncio
import threading
from typing import Dict, List

from tests.gui.helpers import wait_until

RECORDED = ["clear_page", "jsonl", "set_page", "delete_object_id", "restore_from_files"]
"""The methods of `OpenHaspClient` that `Plates` records."""


class Broker:
    """The MQTT connections of the window: what they listen to, and the events the test sends to them."""

    def __init__(self):
        self.clients: List["Client"] = []

    def client(self, device: str) -> "Client":
        """:return: the connection of a device that is still open"""
        [client] = [client for client in self.clients if client.device == device and not client.closed]
        return client

    def report(self, device: str, path: str, payload: str):
        """A message of the plate of a device, e.g. its LWT."""
        wait_until(lambda: path in self.client(device).callbacks)
        asyncio.run(self.client(device).callbacks[path]("", payload.encode("utf-8")))


class Client:
    def __init__(self, broker: Broker, device):
        self.device = device.name
        self.listeners = []
        self.callbacks: Dict[str, object] = {}
        self.cancelled = 0
        broker.clients.append(self)

    @property
    def closed(self) -> bool:
        return not self.listeners and self.cancelled == 2

    def add_connection_listener(self, listener):
        self.listeners.append(listener)

    def remove_connection_listener(self, listener):
        self.listeners.remove(listener)

    async def listen_event(self, path, callback):
        self.callbacks[path] = callback

    async def cancel_callback(self, callback):
        self.cancelled += 1


class Plates:
    """What is sent to the plates, per device."""

    def __init__(self):
        self._lock = threading.Lock()
        self._calls: Dict[str, List[tuple]] = {}

    def record(self, device: str, *call):
        with self._lock:
            self._calls.setdefault(device, []).append(call)

    def calls(self, device: str) -> List[tuple]:
        with self._lock:
            return list(self._calls.get(device, []))

    def clear(self):
        with self._lock:
            self._calls.clear()

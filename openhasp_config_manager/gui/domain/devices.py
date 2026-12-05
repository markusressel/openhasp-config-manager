"""The devices of the config directory as the Devices list shows them, and what can be done with one."""

from dataclasses import dataclass
from enum import Enum
from typing import Optional

from openhasp_config_manager.gui.domain.connection import ConnectionStatus


@dataclass(frozen=True)
class DeviceRow:
    """A device of the config directory in the Devices panel; `connection` only while it is open (it has a tab)."""

    device: str
    connection: Optional[ConnectionStatus] = None
    live: bool = False

    @property
    def is_open(self) -> bool:
        return self.connection is not None


class DeviceAction(Enum):
    """What the context menu of a row asks for."""

    OPEN = "open"
    CLOSE = "close"
    DEPLOY = "deploy"
    RESTORE_PLATE = "restore_plate"
    REBOOT = "reboot"
    CONFIG = "config"

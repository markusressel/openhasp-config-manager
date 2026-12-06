"""The backend of the Devices view (`app.devices`): a stub until Phase 2 ports the list of the devices."""

from typing import TYPE_CHECKING

from openhasp_config_manager.gui.quick.engine import qml_file
from openhasp_config_manager.gui.quick.part import PartBackend

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App


class DevicesBackend(PartBackend):
    name = "devices"

    def __init__(self, app: "App"):
        super().__init__(app)
        app.toolWindows.provide("devices_dock", qml_file("Ohcm.Devices", "DevicesView"))

"""
The backend of the Live device view (`app.liveDevice`): a stub until Phase 2 ports the device controls and the
screenshots. Its header has *Refresh* already (`live_device.refresh`), to show how a part puts buttons there.
"""

from typing import TYPE_CHECKING

from openhasp_config_manager.gui.quick.engine import qml_file
from openhasp_config_manager.gui.quick.part import PartBackend
from openhasp_config_manager.gui.quick.window.tool_windows import HeaderAction

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App

VIEW = "live_device_dock"
REFRESH = "live_device.refresh"


class LiveDeviceBackend(PartBackend):
    name = "liveDevice"

    def __init__(self, app: "App"):
        super().__init__(app)
        app.toolWindows.provide(VIEW, qml_file("Ohcm.Devices", "LiveDeviceView"))
        app.commands.add(REFRESH, self.refresh, enabled=lambda: app.tabs.active is not None)
        app.commands.refresh_on(app.tabs.activeChanged)
        app.toolWindows.provide_actions(VIEW, [HeaderAction(REFRESH, "refresh", "Take a screenshot of the plate now")])

    def refresh(self) -> None:
        """Take a screenshot now (Phase 2)."""

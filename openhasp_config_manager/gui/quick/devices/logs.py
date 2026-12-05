"""
The backend of the Logs view (`app.logs`): a stub until Phase 2 ports the logs of the plates. Its header has *Follow*
and *Clear* already (`logs.follow`, `logs.clear`), to show how a part puts buttons there.
"""

from typing import TYPE_CHECKING

from openhasp_config_manager.gui.quick.engine import qml_file
from openhasp_config_manager.gui.quick.part import PartBackend
from openhasp_config_manager.gui.quick.window.tool_windows import HeaderAction

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App

VIEW = "logs_dock"
CLEAR, FOLLOW = "logs.clear", "logs.follow"


class LogsBackend(PartBackend):
    name = "logs"

    def __init__(self, app: "App"):
        super().__init__(app)
        self.following = True
        app.toolWindows.provide(VIEW, qml_file("Ohcm.Devices", "LogsView"))
        app.commands.add(CLEAR, self.clear)
        app.commands.add(FOLLOW, self.toggle_follow, checked=lambda: self.following)
        app.toolWindows.provide_actions(
            VIEW,
            [
                HeaderAction(FOLLOW, "arrow-collapse-down", "Follow: keep the newest line in view"),
                HeaderAction(CLEAR, "delete-sweep-outline", "Clear the log of the plate"),
            ],
        )

    def clear(self) -> None:
        """Clear the log of the active tab's plate (Phase 2)."""

    def toggle_follow(self) -> None:
        self.following = not self.following

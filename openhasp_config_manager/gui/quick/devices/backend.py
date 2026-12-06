"""
The backend of the Devices view (`app.devices`, port of `gui/qt/widgets/devices_panel.py` and the device actions of
`MainWindow`): a row per device of the config directory, the open ones (with a tab) with their plate, the others
dimmed; a click opens the tab of a device, its context menu has what can be done with it. Below the list it shows the
problems of a deployment that failed (`app.draftActions.deployProblems`, which replaces the widget window's
`DeployProblemsDialog`): the view opens when there are new ones.
"""

from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, Optional

from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot

from openhasp_config_manager.gui.domain.devices import DeviceAction, DeviceRow
from openhasp_config_manager.gui.domain.draft.page_objects import page_label
from openhasp_config_manager.gui.quick.engine import qml_file
from openhasp_config_manager.gui.quick.models import KeyedListModel
from openhasp_config_manager.gui.quick.part import PartBackend
from openhasp_config_manager.gui.quick.shared.config import EMPTY, ERROR, LOADING
from openhasp_config_manager.gui.quick.shared.plates import tone_of
from openhasp_config_manager.gui.quick.window.menus import RELOAD
from openhasp_config_manager.gui.quick.window.tool_windows import HeaderAction
from openhasp_config_manager.manager import CONFIG_FILE_NAME

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App

VIEW = "devices_dock"

LIVE = "live"
"""The entry of the context menu that turns Live preview on or off (it is no `DeviceAction`)."""


def row_values(row: DeviceRow, active: bool) -> Dict[str, Any]:
    """
    A device as its row shows it, every key always there: an open one with the state of its plate (`connection`,
    `tone`, `live`, the page it shows, what is wrong), a closed one dimmed.
    """
    if not row.is_open:
        return {
            "name": row.device,
            "open": False,
            "active": False,
            "connection": "Not open",
            "tone": "neutral",
            "live": False,
            "page": "",
            "problems": "",
            "tooltip": "Click to open the device; its plate is connected while it is open",
        }
    status = row.connection
    text, severity = status.link_summary
    if status.sending:
        text = f"{text}  ·  Sending…"
    _summary, worst = status.summary
    lines = [status.details]
    if row.live:
        lines.append("Live preview is on: the draft is sent to the plate while you edit it.")
    return {
        "name": row.device,
        "open": True,
        "active": active,
        "connection": text,
        # out of sync pages make it a warning, as in the status bar
        "tone": tone_of(worst),
        "live": row.live,
        "page": "" if status.page is None else page_label(status.page),
        "problems": "; ".join(status.problems),
        "tooltip": "\n".join(lines),
    }


def _entry(text: str, icon: str, enabled: bool = True, checked: bool = False) -> Dict[str, Any]:
    return {"text": text, "icon": icon, "enabled": enabled, "checked": checked}


def menu_entries(row: Optional[DeviceRow], active: bool) -> Dict[str, Dict[str, Any]]:
    """
    The context menu of the row of a device, by the id of each entry (the values of `DeviceAction` and `LIVE`): its
    text, icon, whether it is enabled and (Live preview) checked. Every entry is always there.
    """
    is_open = row is not None and row.is_open
    return {
        DeviceAction.OPEN.value: _entry("Show" if is_open else "Open", "tab" if is_open else "tab-plus", not active),
        DeviceAction.CLOSE.value: _entry("Close", "close", is_open),
        LIVE: _entry("Live preview", "broadcast", is_open, is_open and row.live),
        DeviceAction.DEPLOY.value: _entry("Deploy", "upload", is_open),
        DeviceAction.RESTORE_PLATE.value: _entry("Restore plate", "backup-restore", is_open),
        DeviceAction.REBOOT.value: _entry("Reboot…", "restart", is_open),
        DeviceAction.CONFIG.value: _entry("Open config.json", "cog-outline"),
    }


class DevicesBackend(PartBackend):
    """See the module."""

    name = "devices"

    messageChanged = pyqtSignal()
    # new problems of a deployment: the view scrolls to them
    problemsShown = pyqtSignal()

    def __init__(self, app: "App"):
        super().__init__(app)
        self._rows = KeyedListModel(self)
        app.toolWindows.provide(VIEW, qml_file("Ohcm.Devices", "DevicesView"))
        app.toolWindows.provide_actions(VIEW, [HeaderAction(RELOAD, "refresh", "Reload the config directory (Ctrl+R)")])
        app.plates.rowsChanged.connect(self._update)
        app.config.devicesChanged.connect(self._update)
        app.config.stateChanged.connect(self._on_config_state)
        app.tabs.activeChanged.connect(lambda *_: self._update())
        # `app.draftActions` is made after the parts: follow its problems once it is there
        self._later = QTimer(self)
        self._later.setSingleShot(True)
        self._later.timeout.connect(lambda: app.draftActions.deployProblemsChanged.connect(self._on_deploy_problems))
        self._later.start(0)
        self._update()

    # --- QML ---

    @pyqtProperty(QObject, constant=True)
    def rows(self) -> KeyedListModel:
        """The devices: rows of `row_values` by the name of the device."""
        return self._rows

    @pyqtProperty(str, notify=messageChanged)
    def message(self) -> str:
        """Why the list is empty, "" while it has rows."""
        state = self.app.config.state
        if state == LOADING:
            return "Loading devices…"
        if state == ERROR:
            return "Could not load the devices."
        if state == EMPTY:
            return "No devices found."
        return ""

    @pyqtSlot(str, result="QVariantMap")
    def menu(self, name: str) -> Dict[str, Dict[str, Any]]:
        """The context menu of the row of a device (see `menu_entries`)."""
        row = next((row for row in self.app.plates.rows() if row.device == name), None)
        return menu_entries(row, active=self._active_name() == name)

    @pyqtSlot(str)
    def open(self, name: str):
        """A click on the row of a device: open its tab, or focus it."""
        self.app.tabs.openDevice(name)

    @pyqtSlot(str, bool)
    def setLive(self, name: str, on: bool):
        self.app.plates.setLive(name, on)

    @pyqtSlot(str, str)
    def act(self, name: str, action: str):
        """An entry of the context menu of a device (an id of `menu_entries`)."""
        if action == LIVE:
            self.setLive(name, not self.app.plates.is_live(name))
        elif action == DeviceAction.OPEN.value:
            self.open(name)
        elif action == DeviceAction.CLOSE.value:
            self.app.tabs.close_device(name)
        elif action == DeviceAction.RESTORE_PLATE.value:
            self.app.plates.restore(name)
        elif action == DeviceAction.DEPLOY.value:
            # a deployment is of the device of the active tab
            self.open(name)
            tab = self.app.tabs.active
            if tab is not None and tab.name == name and tab.device is not None:
                self.app.draftActions.deploy()
        elif action == DeviceAction.REBOOT.value:
            self.app.liveDevice.reboot_device(name)
        elif action == DeviceAction.CONFIG.value:
            device = self.app.config.device(name)
            if device is not None:
                self.app.shell.reveal(Path(device.path, CONFIG_FILE_NAME), 1)
        else:
            raise ValueError(f"no action {action!r} of a device")

    @pyqtSlot(str, int)
    def reveal(self, path: str, line: int):
        """The location of a problem of a deployment: its file at the line (1 for the whole file)."""
        self.app.shell.reveal(Path(path), max(1, line))

    # --- Python ---

    def _active_name(self) -> Optional[str]:
        tab = self.app.tabs.active
        return None if tab is None else tab.name

    def _update(self):
        active = self._active_name()
        self._rows.show([(row.device, row_values(row, row.device == active)) for row in self.app.plates.rows()])

    def _on_config_state(self):
        self._update()
        self.messageChanged.emit()

    def _on_deploy_problems(self):
        if self.app.draftActions.deployProblems.count:
            self.app.toolWindows.open(VIEW)
            self.problemsShown.emit()

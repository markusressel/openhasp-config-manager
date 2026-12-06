"""
The backend of the Logs view (`app.logs`, port of `gui/qt/window/device_logs.py`, `widgets/log_view.py` and
`window/log_colors.py`): a log per open device, kept while it has a tab, so switching tabs shows the earlier lines of a
device again; the view shows the log of the active tab's device (`lines`, an empty one without a tab).

Every log streams while the view is open (`toolWindows.viewOpened`, shown or behind another view of its place), also
those of the tabs in the background, and none while it is closed: the plate allows one telnet connection, so there is
none while nobody looks. The level of a line is the ANSI color the plate sends (`debug.ansi`); while it sends none,
`colorsMissing` offers to turn them on (`enableColors`). The header of the view has *Follow* (keep the newest line in
view) and *Clear*.

Lines are selected in the view (`LogLines`); Edit > Copy (Ctrl+C, while the view has the focus) and its context menu copy
them as plain text, the menu also every line shown (*Copy all*).
"""

from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication

from openhasp_config_manager.gui.domain.device_config_text import set_debug_ansi
from openhasp_config_manager.gui.domain.log_history import LogHistory, LogLinkState, describe_link, link_label, matches
from openhasp_config_manager.gui.qtcore.log_stream import LogStreamController
from openhasp_config_manager.gui.qtcore.operations import BusyState, error_text, run_busy
from openhasp_config_manager.gui.quick.devices.log_lines import LogLines
from openhasp_config_manager.gui.quick.engine import qml_file
from openhasp_config_manager.gui.quick.part import PartBackend
from openhasp_config_manager.gui.quick.window.menus import COPY
from openhasp_config_manager.gui.quick.window.dialogs import CANCEL, Button
from openhasp_config_manager.gui.quick.window.tool_windows import HeaderAction
from openhasp_config_manager.manager import CONFIG_FILE_NAME
from openhasp_config_manager.openhasp_client.logs import LogEntry

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App

VIEW = "logs_dock"
CLEAR, FOLLOW = "logs.clear", "logs.follow"
BOTH, PLATE_ONLY = "config_and_plate", "plate_only"

TONES = {"hint": "neutral", "success": "good", "error": "bad"}
"""The tone of the status pill for each role of `describe_link`."""


class DeviceLog:
    """The log of one open device: its entries (at most `MAX_ENTRIES`), the lines shown of them, and its stream."""

    def __init__(self, stream: LogStreamController, parent: QObject):
        self.stream = stream
        self.history = LogHistory()
        self.lines = LogLines(parent=parent)
        # the filter the lines were made with
        self.query = ""
        self.state = LogLinkState.NO_DEVICE
        self.error = ""

    def add(self, entries: List[LogEntry]):
        self.history.add(entries)
        self.lines.append(entry for entry in entries if matches(entry, self.query))

    def show(self, query: str):
        if query != self.query:
            self.query = query
            self.lines.reset(self.history.filtered(query))

    def clear(self):
        self.history.clear()
        self.lines.clear()


class LogsBackend(PartBackend):
    """See the module."""

    name = "logs"

    activeChanged = pyqtSignal()
    linkChanged = pyqtSignal()
    colorsMissingChanged = pyqtSignal()
    filterChanged = pyqtSignal()
    followingChanged = pyqtSignal()
    # the view goes to the newest line (Follow was turned on)
    followRequested = pyqtSignal()

    def __init__(self, app: "App"):
        super().__init__(app)
        self.following = True
        self._query = ""
        self._open = app.toolWindows.isOpen(VIEW)
        self._busy = BusyState(self)
        self._logs: Dict[str, DeviceLog] = {}
        # the log shown (None only while the first is made: a stream reports its state as it starts)
        self.active: Optional[DeviceLog] = None
        self._default = self._create()
        self.active = self._default

        app.toolWindows.provide(VIEW, qml_file("Ohcm.Devices", "LogsView"))
        app.commands.add(CLEAR, self.clear)
        app.commands.add(FOLLOW, self.toggle_follow, checked=lambda: self.following)
        app.toolWindows.provide_actions(
            VIEW,
            [
                HeaderAction(FOLLOW, "arrow-collapse-down", "Follow: keep the newest line in view"),
                HeaderAction(CLEAR, "delete-sweep-outline", "Clear the log of the plate (the plate keeps no history)"),
            ],
        )
        app.toolWindows.viewOpened.connect(self._on_view_opened)
        app.tabs.activeChanged.connect(lambda *_: self._on_active_changed())
        app.tabs.deviceLoaded.connect(lambda name, device: self.log_of(name).stream.set_device(device))
        app.tabs.tabClosed.connect(lambda _id: self._drop_closed())

    # --- QML ---

    @pyqtProperty(QObject, notify=activeChanged)
    def lines(self) -> LogLines:
        """The lines of the log of the active tab's device (see `LogLines`)."""
        return self.active.lines

    @pyqtProperty("QVariantMap", notify=linkChanged)
    def link(self) -> Dict[str, Any]:
        """The connection of the shown log: `{label, text, tone}` (a short label for the pill, the whole text)."""
        text, role = describe_link(self.active.state, self.active.error or None)
        return {"label": link_label(self.active.state), "text": text, "tone": TONES[role]}

    @pyqtProperty(bool, notify=colorsMissingChanged)
    def colorsMissing(self) -> bool:
        """Whether the plate sends no colors, so the levels of the lines are only guessed."""
        return self.active.stream.colors_missing

    @pyqtProperty(str, notify=filterChanged)
    def filter(self) -> str:
        return self._query

    @pyqtSlot(str)
    def setFilter(self, text: str):
        """Only the lines that contain the text (ignoring case)."""
        query = text.strip()
        if query != self._query:
            self._query = query
            self.active.show(query)
            self.filterChanged.emit()
            if self.following:
                self.followRequested.emit()

    @pyqtProperty(bool, notify=followingChanged)
    def isFollowing(self) -> bool:
        return self.following

    @pyqtSlot(bool)
    def scrolled(self, at_end: bool):
        """The user scrolled the log: up stops following it, back to the end follows it again."""
        self._set_following(at_end)

    @pyqtSlot()
    def copySelection(self):
        """Copies the selected lines of the shown log."""
        text = self.active.lines.selected_text()
        if text:
            QGuiApplication.clipboard().setText(text)

    @pyqtSlot()
    def copyAll(self):
        """Copies every line the shown log shows (those of the filter)."""
        text = self.active.lines.all_text()
        if text:
            QGuiApplication.clipboard().setText(text)

    def edit(self, action: str) -> None:
        if action == COPY:
            self.copySelection()

    @pyqtSlot()
    def enableColors(self):
        """Asks whether to turn on the colors of the log at the plate of the active tab, and in its `config.json`."""
        device = self._active_device()
        if device is None:
            return
        answer = self.app.asker.ask(
            "Enable colors in the log?",
            f"Ask {device.name} to send colors in its log?",
            (
                Button(BOTH, "Enable and update config.json", "accept"),
                Button(PLATE_ONLY, "Enable on the plate only"),
                Button(CANCEL, "Cancel", "reject"),
            ),
            detail="openHASP tells the level of a log line (error, warning, ...) only with the color of the line. Without "
            "colors the level is guessed from the words of the line.\n\n"
            'This turns on "debug.ansi" of the plate, which also puts the colors into its serial output. It takes effect at '
            "once. A deploy sends the config.json again, so the setting is lost there unless config.json has it too.",
        )
        if answer in (BOTH, PLATE_ONLY) and self._active_device() is device:
            self.enable_colors(update_config=answer == BOTH)

    # --- Python ---

    def log_of(self, name: str) -> DeviceLog:
        """:return: the log of a device, made the first time"""
        log = self._logs.get(name)
        if log is None:
            log = self._logs[name] = self._create()
        return log

    @property
    def logs(self) -> List[DeviceLog]:
        return [self._default, *self._logs.values()]

    def clear(self):
        """Clears the log of the active tab's plate."""
        self.active.clear()

    def toggle_follow(self):
        self._set_following(not self.following)

    def enable_colors(self, update_config: bool):
        """
        Turns on the colors of the log at the plate of the active tab.
        :param update_config: also set it in the `config.json` of the device, so the next deploy keeps it
        """
        device = self._active_device()
        if device is None:
            return
        name = device.name
        if update_config:
            try:
                self._set_ansi_in_config_file(Path(device.path, CONFIG_FILE_NAME))
            except (OSError, ValueError) as ex:
                self.app.status.failed.emit(f"Updating config.json of {name}", error_text(ex))
                return
        run_busy(
            self.active.stream.set_colors(True),
            self._busy,
            self.app.status,
            f"Enabling colors in the log of {name}",
            success_message=f"{name} sends colors in its log now",
        )

    def shutdown(self):
        for log in self.logs:
            log.stream.stop()

    # --- internals ---

    def _create(self) -> DeviceLog:
        stream = LogStreamController(self)
        log = DeviceLog(stream, self)
        stream.deviceChanged.connect(log.clear)
        stream.entriesReceived.connect(log.add)
        stream.stateChanged.connect(lambda state, error: self._on_state(log, state, error))
        stream.colorsMissingChanged.connect(lambda _missing: self._emit_if_active(log, self.colorsMissingChanged))
        log.lines.selectionChanged.connect(lambda: self._update_editable() if log is self.active else None)
        stream.set_active(self._open)
        return log

    def _on_state(self, log: DeviceLog, state: LogLinkState, error: str):
        log.state, log.error = state, error
        self._emit_if_active(log, self.linkChanged)

    def _update_editable(self):
        """Edit > Copy while lines of the shown log are selected."""
        self.set_editable([COPY] if self.active.lines.hasSelection else [])

    def _emit_if_active(self, log: DeviceLog, signal):
        if log is self.active:
            signal.emit()

    def _active_device(self):
        tab = self.app.tabs.active
        return None if tab is None else tab.device

    def _set_following(self, following: bool):
        if following != self.following:
            self.following = following
            self.followingChanged.emit()
            self.app.commands.refresh()
        if following:
            self.followRequested.emit()

    def _on_active_changed(self):
        tab = self.app.tabs.active
        log = self._default if tab is None else self.log_of(tab.name)
        if log is self.active:
            return
        self.active = log
        log.show(self._query)
        self._update_editable()
        self.activeChanged.emit()
        self.linkChanged.emit()
        self.colorsMissingChanged.emit()
        if self.following:
            self.followRequested.emit()

    def _drop_closed(self):
        """The last tab of a device was closed: its log goes away with its entries."""
        open_names = {tab.name for tab in self.app.tabs.tabs}
        for name in [name for name in self._logs if name not in open_names]:
            log = self._logs.pop(name)
            if log is self.active:
                self._on_active_changed()
            log.stream.stop()
            log.stream.deleteLater()
            log.lines.deleteLater()

    def _on_view_opened(self, name: str, is_open: bool):
        if name == VIEW and is_open != self._open:
            self._open = is_open
            for log in self.logs:
                log.stream.set_active(is_open)

    def _set_ansi_in_config_file(self, path: Path):
        text = path.read_text()
        changed = set_debug_ansi(text, True)
        if changed != text:
            path.write_text(changed)
            self.app.config.wrote(path, changed)

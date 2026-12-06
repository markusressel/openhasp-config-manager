"""
The status bar of the window in Qt Quick (port of `gui/qt/window/status_bar.py`; QML `StatusBar.qml`): the last
operation (`app.status`) with its progress, whether the draft has unsaved changes, the page, the device of the active tab
and the connection to its plate. A click on the connection while pages are out of sync sends the first of them again.

Every value is a complete dict or a plain value: QML needs no guards.
"""

from typing import TYPE_CHECKING, Any, Dict, Optional

from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot

from openhasp_config_manager.gui.domain.connection import LinkState
from openhasp_config_manager.gui.domain.draft.page_objects import page_label
from openhasp_config_manager.gui.domain.gui_state import now
from openhasp_config_manager.gui.quick.shared.follow import ActiveEditor
from openhasp_config_manager.gui.quick.shared.plates import tone_of

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App

READY = "Ready"
SUCCESS, ERROR = "success", "error"


def one_line(text: str) -> str:
    """:return: the text in one line (an error may have several): the bar is one line high, its tip shows all of it"""
    return " ".join(line.strip() for line in text.splitlines() if line.strip())


class StatusBar(QObject):
    """See the module."""

    operationChanged = pyqtSignal()
    progressChanged = pyqtSignal()
    editorChanged = pyqtSignal()
    connectionChanged = pyqtSignal()

    def __init__(self, app: "App", parent: Optional[QObject] = None):
        super().__init__(parent if parent is not None else app)
        self.app = app
        self._operation = {"text": READY, "role": "", "details": ""}
        self._progress = {"shown": False, "value": 0, "total": 0}
        self._running = 0
        self.last_operation: Optional[Dict[str, Any]] = None
        """The last operation that ended, for the state file: `{ok, message, time}`."""
        status = app.status
        status.started.connect(self._on_started)
        status.progressed.connect(self._on_progressed)
        status.succeeded.connect(self._on_succeeded)
        status.failed.connect(self._on_failed)
        app.plates.activeStatusChanged.connect(self.connectionChanged)
        app.tabs.activeChanged.connect(lambda *_: self.editorChanged.emit())
        self._follow = ActiveEditor(
            app.tabs,
            [("pageChanged", self.editorChanged.emit), ("dirtyChanged", self.editorChanged.emit)],
            call_on_switch=False,
            parent=self,
        )

    # --- QML ---

    @pyqtProperty("QVariantMap", notify=operationChanged)
    def operation(self) -> Dict[str, str]:
        """
        `{text, role, details}`: what runs or ran last, in one line; `role` is "" (running, ready), "success" or "error";
        `details` the whole text if it had several lines (for the tip), else "".
        """
        return dict(self._operation)

    @pyqtProperty("QVariantMap", notify=progressChanged)
    def progress(self) -> Dict[str, Any]:
        """`{shown, value, total}` while operations run; `total` 0 while nobody said how far it is."""
        return dict(self._progress)

    @pyqtProperty(bool, notify=editorChanged)
    def dirty(self) -> bool:
        return self.app.tabs.editor.dirty

    @pyqtProperty(str, notify=editorChanged)
    def page(self) -> str:
        """The page of the active tab and how many there are, "" without a draft."""
        editor = self.app.tabs.editor
        if editor.session is None:
            return ""
        return f"{page_label(editor.current_index)}  ·  {len(editor.pages)} pages"

    @pyqtProperty(str, notify=editorChanged)
    def device(self) -> str:
        tab = self.app.tabs.active
        return "No device" if tab is None else tab.name

    @pyqtProperty("QVariantMap", notify=connectionChanged)
    def connection(self) -> Dict[str, Any]:
        """`{shown, text, severity, tone, details, clickable}` of the plate of the active tab."""
        status = self.app.plates.active_connection.status
        text, severity = status.summary
        return {
            "shown": status.link != LinkState.NO_DEVICE,
            "text": text,
            "severity": str(severity),
            "tone": tone_of(severity),
            "details": status.details,
            "clickable": bool(status.out_of_sync_pages),
        }

    @pyqtSlot()
    def connectionClicked(self):
        """Send the first page that is out of sync with the plate again."""
        pages = self.app.plates.active_connection.status.out_of_sync_pages
        if pages:
            self.app.tabs.editor.resync_page(min(pages))

    # --- the operations ---

    def _set_operation(self, text: str, role: str = ""):
        self._operation = {"text": one_line(text), "role": role, "details": text if one_line(text) != text else ""}
        self.operationChanged.emit()

    def _set_progress(self, shown: bool, value: int = 0, total: int = 0):
        progress = {"shown": shown, "value": value, "total": total}
        if progress != self._progress:
            self._progress = progress
            self.progressChanged.emit()

    def _on_started(self, description: str):
        self._running += 1
        self._set_operation(f"{description}…")
        self._set_progress(True)

    def _on_progressed(self, done: int, total: int):
        self._set_progress(True, done, total)

    def _on_succeeded(self, message: str):
        self._finish()
        self._set_operation(message, SUCCESS)
        self.last_operation = {"ok": True, "message": message, "time": now()}

    def _on_failed(self, description: str, error: str):
        self._finish()
        self._set_operation(f"{description} failed: {error}", ERROR)
        self.last_operation = {"ok": False, "message": f"{description}: {error}", "time": now()}

    def _finish(self):
        self._running = max(0, self._running - 1)
        if self._running == 0:
            self._set_progress(False)

    def stop(self):
        self._follow.stop()

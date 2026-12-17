"""
The backend of a part of the window (the preview, the properties, the code editor, the files, the devices): the base the
parts of Phase 2 of the move to Qt Quick fill in (`docs/development/qt-quick-migration.md`, "Contracts for Phase 2").

A part says which actions of the Edit menu it does while it has the focus (`editable`: `undo`, `redo`, `cut`, `copy`,
`paste`, `duplicate`, `remove`) and does them in `edit(action)`. Its QML root is a `PartScope { part: "<name>" }`
(`Ohcm.Window`), which tells the shell when it gets the focus; the shell sends the Edit menu there (`window/shell.py`).
`shutdown()` is called once when the window closes, before the shared backends stop.
"""

import logging
from collections.abc import Sequence
from typing import TYPE_CHECKING, Optional

from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App

log = logging.getLogger(__name__)

EDIT_ACTIONS = ("undo", "redo", "cut", "copy", "paste", "duplicate", "remove")
"""The actions of the Edit menu that go to the part with the focus."""


class PartBackend(QObject):
    """See the module. `name` is what its `PartScope` says (`preview`, `properties`, `code`, `files`, `devices`, ...)."""

    editableChanged = pyqtSignal()

    name = ""

    def __init__(self, app: "App", parent: Optional[QObject] = None) -> None:
        super().__init__(parent if parent is not None else app)
        self.app = app
        self._editable: list[str] = []

    @pyqtProperty("QStringList", notify=editableChanged)
    def editable(self) -> list[str]:
        """The actions of the Edit menu the part does now (see `EDIT_ACTIONS`)."""
        return list(self._editable)

    def set_editable(self, actions: Sequence[str]) -> None:
        actions = list(actions)
        if actions != self._editable:
            self._editable = actions
            self.editableChanged.emit()

    @pyqtSlot(str)
    def edit(self, action: str) -> None:
        """Does an action of `editable` (the shell asks only for those)."""
        log.debug("%s does no %s", type(self).__name__, action)

    def shutdown(self) -> None:
        """The window closes: stop what runs (connections, timers)."""

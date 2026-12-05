"""
Following the editor of the active tab from Python: `ActiveEditor(tabs, [("selectionChanged", slot), ...])` connects the
slots to those signals of `tabs.editor`, and moves them to the next editor when another tab becomes the active one (the
slots are called once then, with no arguments, unless `call_on_switch` is False). QML binds to `app.tabs.editor.*`
itself and needs none of this.
"""

from typing import Callable, List, Optional, Sequence, Tuple

from PyQt6.QtCore import QObject

from openhasp_config_manager.gui.quick.shared.editor_state import EditorState
from openhasp_config_manager.gui.quick.shared.tabs import Tabs

Connection = Tuple[str, Callable[..., None]]
"""The name of a signal of `EditorState`, and the slot it calls."""


class ActiveEditor(QObject):
    """See the module."""

    def __init__(
        self,
        tabs: Tabs,
        connections: Sequence[Connection],
        call_on_switch: bool = True,
        parent: Optional[QObject] = None,
    ):
        """:param call_on_switch: call each slot once (without arguments) when another editor is followed"""
        super().__init__(parent or tabs)
        self._tabs = tabs
        self._connections = list(connections)
        self._call_on_switch = call_on_switch
        self._editor: Optional[EditorState] = None
        self._connected: List[Tuple[str, object]] = []
        tabs.activeChanged.connect(self._follow)
        self._follow()

    @property
    def editor(self) -> EditorState:
        """The editor that is followed: `tabs.editor`."""
        return self._tabs.editor

    def _follow(self, *_):
        editor = self._tabs.editor
        if editor is self._editor:
            return
        self._disconnect()
        self._editor = editor
        for name, slot in self._connections:
            self._connected.append((name, getattr(editor, name).connect(slot)))
        if self._call_on_switch:
            for _name, slot in self._connections:
                slot()

    def _disconnect(self):
        editor = self._editor
        if editor is not None:
            from PyQt6 import sip

            if not sip.isdeleted(editor):
                for name, connection in self._connected:
                    getattr(editor, name).disconnect(connection)
        self._connected = []
        self._editor = None

    def stop(self):
        """Follow no editor anymore."""
        self._tabs.activeChanged.disconnect(self._follow)
        self._disconnect()

"""
The backend of the Properties and the Page JSONL views (`app.properties`): the inspector of the selected objects
(`inspector`, see `inspector.py`) and the JSONL of the page (`pageJsonl`, see `page_jsonl.py`).

While the Properties view has the focus, the Edit menu's Copy, Paste, Duplicate and Remove act on the selected objects, as
in the preview (a text field takes its own keys first).
"""

from typing import TYPE_CHECKING

from PyQt6.QtCore import QObject, pyqtProperty

from openhasp_config_manager.gui.quick.engine import qml_file
from openhasp_config_manager.gui.quick.part import PartBackend
from openhasp_config_manager.gui.quick.properties.inspector import Inspector
from openhasp_config_manager.gui.quick.properties.page_jsonl import PageJsonl
from openhasp_config_manager.gui.quick.shared.follow import ActiveEditor
from openhasp_config_manager.gui.quick.window.tool_windows import HeaderAction

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App

PROPERTIES, PAGE_JSONL = "properties_dock", "page_jsonl_dock"
COPY_JSONL = "page_jsonl.copy"


class PropertiesBackend(PartBackend):
    name = "properties"

    def __init__(self, app: "App"):
        super().__init__(app)
        self._inspector = Inspector(app, parent=self)
        self._page_jsonl = PageJsonl(app, parent=self)
        self._follow = ActiveEditor(
            app.tabs,
            [(signal, self._update_editable) for signal in ("selectionChanged", "modeChanged", "pageChanged")],
            parent=self,
        )
        app.toolWindows.provide(PROPERTIES, qml_file("Ohcm.Properties", "PropertiesView"))
        app.toolWindows.provide(PAGE_JSONL, qml_file("Ohcm.Properties", "PageJsonlView"))
        app.commands.add(COPY_JSONL, self._page_jsonl.copy, enabled=lambda: bool(self._page_jsonl.lines))
        app.commands.refresh_on(self._page_jsonl.linesChanged)
        app.toolWindows.provide_actions(PAGE_JSONL, [HeaderAction(COPY_JSONL, "content-copy", "Copy the JSONL of the page")])

    @pyqtProperty(QObject, constant=True)
    def inspector(self) -> Inspector:
        return self._inspector

    @pyqtProperty(QObject, constant=True)
    def pageJsonl(self) -> PageJsonl:
        return self._page_jsonl

    def _update_editable(self, *_):
        editor = self.app.tabs.editor
        selected = editor.edit_mode and bool(editor.selected)
        possible = (("copy", selected), ("paste", editor.session is not None), ("duplicate", selected), ("remove", selected))
        self.set_editable([action for action, on in possible if on])

    def edit(self, action: str) -> None:
        objects = self.app.tabs.editor.objects
        if action == "copy":
            objects.copy_selected()
        elif action == "paste":
            objects.paste()
        elif action == "duplicate":
            objects.duplicate_selected()
        elif action == "remove":
            objects.remove_selected()
        else:
            raise ValueError(f"the properties do no {action!r}")

    def shutdown(self) -> None:
        self._follow.stop()
        self._inspector.stop()
        self._page_jsonl.stop()

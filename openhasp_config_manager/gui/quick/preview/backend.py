"""
The backend of the preview (`app.preview`), the center of the window: a stub until Phase 2 ports the painted plate.

What the window needs of it already is here: the Edit menu's actions on the selected objects (`editable`, `edit`), the
zoom (`edit("zoom_in" | "zoom_out" | "zoom_fit")`, `fits`), *Reset interactions* (`edit("reset_interactions")`) and the
image of a tab for the state file (`render_png(editor)`, None while there is no painted preview).
"""

from typing import TYPE_CHECKING, Optional

from PyQt6.QtCore import pyqtProperty, pyqtSignal

from openhasp_config_manager.gui.quick.engine import qml_file
from openhasp_config_manager.gui.quick.part import PartBackend
from openhasp_config_manager.gui.quick.shared.editor_state import EditorState
from openhasp_config_manager.gui.quick.shared.follow import ActiveEditor

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App

ZOOM_IN, ZOOM_OUT, ZOOM_FIT, RESET_INTERACTIONS = "zoom_in", "zoom_out", "zoom_fit", "reset_interactions"


class PreviewBackend(PartBackend):
    """See the module."""

    name = "preview"
    fitsChanged = pyqtSignal()

    def __init__(self, app: "App"):
        super().__init__(app)
        self._fits = True
        self._follow = ActiveEditor(
            app.tabs,
            [(signal, self._update_editable) for signal in ("selectionChanged", "modeChanged", "pageChanged")],
            parent=self,
        )
        app.toolWindows.provide_center(qml_file("Ohcm.Preview", "PreviewView"))

    @property
    def editor(self) -> EditorState:
        return self.app.tabs.editor

    @pyqtProperty(bool, notify=fitsChanged)
    def fits(self) -> bool:
        """The zoom follows the size of the window (*Fit to window*); zooming turns it off."""
        return self._fits

    def _set_fits(self, fits: bool):
        if fits != self._fits:
            self._fits = fits
            self.fitsChanged.emit()

    def _update_editable(self, *_):
        editor = self.editor
        selected = editor.edit_mode and bool(editor.selected)
        possible = (("copy", selected), ("paste", editor.session is not None), ("duplicate", selected), ("remove", selected))
        self.set_editable([action for action, on in possible if on])

    def edit(self, action: str) -> None:
        objects = self.editor.objects
        if action == "copy":
            objects.copy_selected()
        elif action == "paste":
            objects.paste()
        elif action == "duplicate":
            objects.duplicate_selected()
        elif action == "remove":
            objects.remove_selected()
        elif action in (ZOOM_IN, ZOOM_OUT):
            self._set_fits(False)
        elif action == ZOOM_FIT:
            self._set_fits(not self._fits)
        elif action != RESET_INTERACTIONS:
            raise ValueError(f"the preview does no {action!r}")

    def render_png(self, editor: EditorState) -> Optional[bytes]:
        """The plate as the tab of `editor` shows it, as a PNG image; None until the preview is painted (Phase 2)."""
        return None

    def shutdown(self) -> None:
        self._follow.stop()

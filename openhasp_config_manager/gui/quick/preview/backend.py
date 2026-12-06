"""
The backend of the preview (`app.preview`), the center of the window: the plate of the active tab, painted by
`PlateCanvas` (`canvas.py`) from a `PlateView` (`view.py`) per tab, with the floating bars and panels of
`Ohcm.Preview` around it.

- A `PlateView` per tab id keeps the zoom, the fit and what touching the objects changed (`RuntimeState`) of its tab; it
  is made when the tab first shows and dropped when it closes (`tabs.tabClosed`). `view` is the active tab's.
- The Edit menu: copy, paste (where the mouse is over the plate), duplicate and remove of the selected objects
  (`editable`, `edit`); the zoom (`edit("zoom_in" | "zoom_out" | "zoom_fit")`, `fits`), *Reset interactions*.
- The plate is darkened like the screen of the device (`app.plates.screen`).
- The panels: the problems of the page (`problems`, `problemsSummary`, `selectProblem`), the object types to add
  (`widgetTypes`, `addObject`), the part bar's instances (`partInstances`).
- The image of a tab for the state file (`render_png(editor)`).
"""

from typing import TYPE_CHECKING, Any, Dict, List, Optional

from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot

from openhasp_config_manager.gui.domain.draft.page_objects import WIDGET_TYPES, OpenHASPWidgetType
from openhasp_config_manager.gui.domain.preview_overlays import problems_summary, short_instance
from openhasp_config_manager.gui.domain.problems import Severity
from openhasp_config_manager.gui.quick.engine import qml_file
from openhasp_config_manager.gui.quick.models import KeyedListModel
from openhasp_config_manager.gui.quick.part import PartBackend
from openhasp_config_manager.gui.quick.preview.canvas import register_types
from openhasp_config_manager.gui.quick.preview.view import PlateView
from openhasp_config_manager.gui.quick.shared.editor_state import EditorState
from openhasp_config_manager.gui.quick.shared.follow import ActiveEditor

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App

ZOOM_IN, ZOOM_OUT, ZOOM_FIT, RESET_INTERACTIONS = "zoom_in", "zoom_out", "zoom_fit", "reset_interactions"
NO_TAB = ""
"""The key of the view of the editor that shows while there is no tab (`tabs.editor` is never None)."""


class PreviewBackend(PartBackend):
    """See the module."""

    name = "preview"
    fitsChanged = pyqtSignal()
    viewChanged = pyqtSignal()
    problemsChanged = pyqtSignal()
    # what the panels of the active editor show changed: the part bar, whether objects can be added
    editorChanged = pyqtSignal()

    def __init__(self, app: "App"):
        super().__init__(app)
        register_types()
        self._views: Dict[str, PlateView] = {}
        self._view: Optional[PlateView] = None
        self._problems = KeyedListModel(self)
        self._problems_summary = {"text": "", "severity": str(Severity.WARNING)}
        self._follow = ActiveEditor(
            app.tabs,
            [
                ("selectionChanged", self._update_editable),
                ("modeChanged", self._update_editable),
                ("pageChanged", self._on_page_changed),
                ("problemsChanged", self._update_problems),
                ("partChanged", lambda *_: self.editorChanged.emit()),
            ],
            parent=self,
        )
        app.tabs.activeChanged.connect(self._on_active_changed)
        app.tabs.tabClosed.connect(self._on_tab_closed)
        app.plates.screenStateChanged.connect(self._on_screen_changed)
        self._on_active_changed()
        app.toolWindows.provide_center(qml_file("Ohcm.Preview", "PreviewView"))

    @property
    def editor(self) -> EditorState:
        return self.app.tabs.editor

    # --- the views of the tabs ---

    @pyqtProperty(QObject, notify=viewChanged)
    def view(self) -> PlateView:
        """The plate of the active tab (of the editor without a tab while there is none)."""
        return self._view

    def view_of(self, editor: EditorState) -> Optional[PlateView]:
        """:return: the view of the tab of an editor, None if it never showed"""
        return next((view for view in self._views.values() if view.editor is editor), None)

    def _on_active_changed(self, *_):
        tab = self.app.tabs.active
        key = NO_TAB if tab is None else tab.id
        if tab is not None and NO_TAB in self._views:
            # the editor without a tab was handed over to this tab, which has a view of its own (and may delete it)
            self._drop(self._views.pop(NO_TAB))
        editor = self.app.tabs.editor
        view = self._views.get(key)
        if view is None or view.editor is not editor:
            if view is not None:
                self._drop(view)
            view = PlateView(editor, parent=self)
            view.fitsChanged.connect(self._on_view_fits_changed)
            self._views[key] = view
            if tab is not None:
                view.set_screen(*self.app.plates.screen(tab.name))
        if view is not self._view:
            previous, self._view = self._view, view
            self.viewChanged.emit()
            self.fitsChanged.emit()
            if previous is not None and not any(previous is kept for kept in self._views.values()):
                # its tab closed while it showed (see `_drop`)
                previous.deleteLater()
        self.editorChanged.emit()

    def _on_tab_closed(self, tab_id: str):
        view = self._views.pop(tab_id, None)
        if view is not None:
            self._drop(view)

    def _drop(self, view: PlateView):
        view.stop()
        if view is self._view:
            # the next one comes with `activeChanged`; until then QML keeps a view that paints nothing new
            return
        view.deleteLater()

    def _on_screen_changed(self, name: str):
        brightness, on = self.app.plates.screen(name)
        for tab in self.app.tabs.of_device(name):
            view = self._views.get(tab.id)
            if view is not None:
                view.set_screen(brightness, on)

    def _on_view_fits_changed(self):
        if self.sender() is self._view:
            self.fitsChanged.emit()

    @pyqtProperty(bool, notify=fitsChanged)
    def fits(self) -> bool:
        """The zoom follows the size of the window (*Fit to window*); zooming turns it off."""
        return self._view.fits

    # --- the Edit menu ---

    def _update_editable(self, *_):
        editor = self.editor
        selected = editor.edit_mode and bool(editor.selected)
        possible = (("copy", selected), ("paste", editor.session is not None), ("duplicate", selected), ("remove", selected))
        self.set_editable([action for action, on in possible if on])

    def _on_page_changed(self, *_):
        self._update_editable()
        self.editorChanged.emit()

    def edit(self, action: str) -> None:
        objects = self.editor.objects
        view = self._view
        if action == "copy":
            objects.copy_selected()
        elif action == "paste":
            objects.paste(view.cursor_plate_position())
        elif action == "duplicate":
            objects.duplicate_selected()
        elif action == "remove":
            objects.remove_selected()
        elif action == ZOOM_IN:
            view.zoom_in()
        elif action == ZOOM_OUT:
            view.zoom_out()
        elif action == ZOOM_FIT:
            view.set_fits(not view.fits)
        elif action == RESET_INTERACTIONS:
            view.host.reset_interactions()
        else:
            raise ValueError(f"the preview does no {action!r}")

    @pyqtSlot(str)
    def trigger(self, action: str):
        """A button of the preview's bars that is no entry of a menu: `zoom_in`, `zoom_out`, `zoom_fit`."""
        self.edit(action)

    @pyqtSlot(float)
    def setZoomSlider(self, position: float):
        self._view.set_zoom_slider(position)

    # --- the panels ---

    @pyqtProperty("QVariantList", constant=True)
    def widgetTypes(self) -> List[Dict[str, str]]:
        """The object types that can be added, for the picker: type, title, description, icon."""
        return [
            {"type": str(widget_type), "title": info.title, "description": info.description, "icon": info.icon}
            for widget_type, info in WIDGET_TYPES.items()
        ]

    @pyqtProperty(bool, notify=editorChanged)
    def canAdd(self) -> bool:
        """Whether objects can be added: the device has files for them."""
        editor = self.editor
        return editor.session is not None and len(editor.working_objects) > 0

    @pyqtSlot(str)
    def addObject(self, widget_type: str):
        if self.canAdd:
            self.editor.objects.add(OpenHASPWidgetType(widget_type))

    @pyqtProperty(QObject, constant=True)
    def problems(self) -> KeyedListModel:
        """The problems of the page: rows of `severity` ("error" | "warning"), `message`."""
        return self._problems

    @pyqtProperty("QVariantMap", notify=problemsChanged)
    def problemsSummary(self) -> Dict[str, Any]:
        """The header of the problems panel: e.g. "2 errors, 1 warning", and the worst severity."""
        return dict(self._problems_summary)

    def _update_problems(self, *_):
        editor = self.editor
        rows, seen = [], set()
        for problem in editor.problems:
            key = f"{editor.session.object_uid(problem.obj)}:{problem.message}"
            while key in seen:
                key += "+"
            seen.add(key)
            rows.append((key, {"severity": str(problem.severity), "message": problem.message}))
        self._problems.show(rows)
        text, severity = problems_summary(editor.problems)
        self._problems_summary = {"text": text, "severity": str(severity)}
        self.problemsChanged.emit()

    @pyqtSlot(str)
    def selectProblem(self, key: str):
        """Select the object of a problem (in Edit mode)."""
        index = self._problems.keys().index(key) if key in self._problems.keys() else -1
        if 0 <= index < len(self.editor.problems):
            self.editor.select([self.editor.problems[index].obj])

    @pyqtProperty("QVariantList", notify=editorChanged)
    def partInstances(self) -> List[Dict[str, str]]:
        """The instances of the part of a part tab, short (without folders) and in full."""
        return [{"short": short_instance(text), "full": text} for text in self.editor.partBar["instances"]]

    # --- images ---

    def render_png(self, editor: EditorState) -> Optional[bytes]:
        """The plate as the tab of `editor` shows it, as a PNG image; None if its tab never showed."""
        from openhasp_config_manager.gui.qt.preview_image import png_bytes

        view = self.view_of(editor)
        if view is None or editor.session is None:
            return None
        return png_bytes(view.render())

    def shutdown(self) -> None:
        self._follow.stop()
        self.app.tabs.activeChanged.disconnect(self._on_active_changed)
        self.app.tabs.tabClosed.disconnect(self._on_tab_closed)
        self.app.plates.screenStateChanged.disconnect(self._on_screen_changed)
        for view in self._views.values():
            view.stop()

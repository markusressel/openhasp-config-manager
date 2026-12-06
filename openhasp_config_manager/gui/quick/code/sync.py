"""
`CodeSync` keeps the text editor (`CodeBackend`) and the draft of the active tab in step: selecting an object shows where it
is written, moving the cursor into an object selects it (on its page), the problems of the page are marked in their files,
the rendered view shows the objects of the file of the current tab, and the open tabs are remembered for the next start.
The port of the widget window's `SourceEditorSync` (`gui/qt/window/source_sync.py`).
"""

from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from orjson import orjson
from PyQt6.QtCore import QObject

from openhasp_config_manager.gui.domain.draft.session import PlateSession
from openhasp_config_manager.gui.domain.file_operations import ConfigFiles
from openhasp_config_manager.gui.domain.gui_state import relative
from openhasp_config_manager.gui.domain.problems import Severity
from openhasp_config_manager.gui.domain.source.cmd_completion import object_types
from openhasp_config_manager.gui.domain.source.issues import SourceIssue
from openhasp_config_manager.gui.domain.variables.definitions import Definition, VariableDefinitions
from openhasp_config_manager.gui.domain.variables.usages import Usage, VariableUsages
from openhasp_config_manager.gui.quick.shared.follow import ActiveEditor

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App
    from openhasp_config_manager.gui.quick.code.backend import CodeBackend


class CodeSync(QObject):
    """See the module."""

    def __init__(self, code: "CodeBackend", app: "App"):
        super().__init__(code)
        self._code = code
        self._app = app
        self._config_dir = code.config_dir
        self._definitions = VariableDefinitions(self._config_dir)
        self._variable_usages: Optional[VariableUsages] = None
        self._restoring = False
        self._stopped = False

        code.variables = self.variables_of_file
        code.object_types = self.object_types_of_file
        code.definitions = self.find_definition
        code.usages_of = self.find_usages
        code.variable_value = self.variable_value
        code.render_text = self.render_text
        code.stateChanged.connect(self._remember_open_files)
        code.stateChanged.connect(self.update_file_view)
        code.modeChanged.connect(self.update_file_view)
        self._follow = ActiveEditor(
            app.tabs,
            [
                ("problemsChanged", self.update_markers),
                ("objectsChanged", self._on_objects_changed),
                ("selectionChanged", self._on_selection_changed),
                ("dirtyChanged", self.update_file_view),
            ],
            parent=self,
        )
        app.tabs.activeChanged.connect(self._on_tab_changed)
        app.tabs.deviceLoaded.connect(self._on_tab_changed)
        self.restore_open_files()

    def stop(self):
        self._stopped = True

    # --- what the editors know of the draft ---

    def _session(self) -> Optional[PlateSession]:
        """The draft of the active tab, None if there is none"""
        return self._app.tabs.editor.session

    def _loaded_session(self) -> Optional[PlateSession]:
        session = self._session()
        return session if session is not None and session.is_loaded else None

    def variables_of_file(self, path: Path) -> List[str]:
        """:return: the template variables a file of the draft can use, for the completion"""
        session = self._loaded_session()
        component = None if session is None else session.component_at(path)
        return [] if component is None else session.variable_names(component.key)

    def object_types_of_file(self, path: Path) -> Dict[str, str]:
        """
        :return: the types of the objects of the loaded device by name (`p1b2` -> `btn`), for the completion in a .cmd file of
            the device or of the common folder; empty for a file of another device
        """
        session = self._loaded_session()
        if session is None or ConfigFiles(self._config_dir).device_of(path) not in (None, session.device.path.resolve()):
            return {}
        return object_types(session.working_objects.values())

    def variable_value(self, path: Path, name: str) -> Any:
        """:return: the value of the variable `name` in a file of the device. :raises KeyError: if it has none"""
        session = self._loaded_session()
        if session is None:
            raise KeyError(name)
        return session.variable_value_at(path, name)

    def render_text(self, path: Path, text: str) -> Optional[str]:
        """:return: what a text with templates renders to in a file of the device, None if no device is loaded"""
        session = self._loaded_session()
        return None if session is None else session.render_text_at(path, text)

    def find_definition(self, path: Path, name: str) -> Optional[Definition]:
        """:return: where the variable `name`, used in a file, is defined"""
        session = self._session()
        device_path = None if session is None else session.device.path
        return self._definitions.find(name, path, device_path)

    def find_usages(self, path: Path, name: str) -> List[Usage]:
        """:return: where the variable `name`, defined in a file, is used (by all devices)"""
        return [] if self._variable_usages is None else self._variable_usages.usages(path, name)

    def _on_tab_changed(self, *_):
        """Another tab, or its device loaded: the hints and the usages of its analysis."""
        tab = self._app.tabs.active
        loaded = None if tab is None else tab.loaded
        if loaded is not None:
            self._code.set_hints(loaded.unused_variables)
            self._variable_usages = loaded.variable_usages
        self.update_markers()
        self.update_file_view()
        self._refresh_values()

    def _refresh_values(self):
        for path in self._code.open_files():
            self._code.editor_of(path).refresh_values()

    # --- open tabs ---

    def restore_open_files(self):
        """Open the files of the last session that still exist."""
        session = self._app.ui_session.session
        self._restoring = True
        try:
            for name in session.open_files:
                path = self._config_dir / name
                if path.is_file():
                    self._code.open_file(path, focus=False)
            current = None if session.current_file is None else self._config_dir / session.current_file
            if current is not None and current.is_file():
                self._code.open_file(current, focus=False)
        finally:
            self._restoring = False
        self._remember_open_files()

    def _remember_open_files(self):
        if self._restoring or self._stopped:
            return
        current = self._code.current_file
        session = self._app.ui_session.session
        open_files = [relative(path, self._config_dir) for path in self._code.open_files()]
        current_file = None if current is None else relative(current, self._config_dir)
        if (session.open_files, session.current_file) != (open_files, current_file):
            session.open_files = open_files
            session.current_file = current_file
            self._app.ui_session.save()

    # --- objects ---

    def _shown_session(self) -> Optional[PlateSession]:
        """
        :return: the draft the page editor of the active tab shows, None while it shows none or not the draft of the tab
            (loading: the draft of a device that is loaded again is shown only when it is ready)
        """
        session = self._loaded_session()
        return session if session is not None and self._app.tabs.session is session else None

    def _on_objects_changed(self, *_):
        self.update_markers()
        self.update_file_view()
        self._refresh_values()

    def _on_selection_changed(self, *_):
        self._reveal_selection()
        self.update_file_view(scroll=True)

    def _reveal_selection(self):
        """Selecting an object in the preview shows where it is written, if the source is visible."""
        session = self._session()
        selected = self._app.tabs.editor.selected
        if len(selected) != 1 or not self._code.shows_source or session is None or session.is_dirty:
            return
        obj = selected[0]
        line = session.line_of(obj)
        if line is None or self._cursor_is_in_object(session, obj):
            return
        component = session.component_of(obj)
        self._code.open_file(component.path, line, focus=False, preview=True)
        self._flash_object(session, obj)

    def _flash_object(self, session: PlateSession, obj: Dict):
        """Highlight the lines of an object in its tab for a moment, if the text is the one the draft was loaded from."""
        component = session.component_of(obj)
        editor = self._code.editor_of(component.path)
        buffer = self._code.buffer_of(component.path)
        if editor is None or buffer is None or buffer.text != component.content:
            return
        index = session.source_index(obj)
        found = next((source for source in editor.objects() if source.index == index), None)
        if found is not None:
            editor.flash_lines(found.start_line, found.end_line)

    def _cursor_is_in_object(self, session: PlateSession, obj: Dict) -> bool:
        """Whether the cursor of the text editor is already in the lines of an object (so it doesn't jump to its first line)."""
        editor = self._code.editor_of(session.component_of(obj).path)
        current = None if editor is None else editor.object_at_cursor()
        return current is not None and current.index == session.source_index(obj)

    def object_at_cursor(self, path: Path, index: int):
        """The user moved the cursor of the text editor into an object: select it in the preview, on its page."""
        editor = self._code.editor_of(path)
        if path != self._code.current_file or editor is None or editor.view is None or not editor.view.has_focus():
            # only when the user moved the cursor, not when the app showed a line
            return
        session = self._shown_session()
        if index < 0 or session is None:
            return
        component = session.component_at(path)
        buffer = self._code.buffer_of(path)
        # the text must be the one the objects of the draft come from, or the indices are not the same
        if component is None or buffer is None or buffer.text != component.content:
            return
        obj = session.object_of_source(component.key, index)
        if obj is None:
            return
        page_editor = self._app.tabs.editor
        page = obj.get("page")
        if isinstance(page, int) and page > 0 and page != page_editor.current_index:
            page_editor.go_to_page(page)
        if page_editor.is_selectable(obj):
            page_editor.select([obj])

    def update_file_view(self, *_, scroll: bool = False):
        """
        The rendered view shows the objects of the file in the current tab, as the draft rendered them from the saved file.
        :param scroll: whether it scrolls to the selected objects (when the selection changed)
        """
        session = self._shown_session()
        path = self._code.current_file
        objects: List[Dict] = []
        out_of_date = False
        if path is None:
            placeholder = "Open a file to see it rendered."
        else:
            found = None if session is None else session.objects_of_file(path)
            objects = found or []
            placeholder = "No objects of this file in the draft." if found is None else "No objects in this file."
            component = None if session is None else session.component_at(path)
            buffer = self._code.buffer_of(path)
            out_of_date = component is not None and buffer is not None and buffer.text != component.content
        selected = self._app.tabs.editor.selected
        lines = [index for index, obj in enumerate(objects) if any(obj is chosen for chosen in selected)]
        text = "\n".join(orjson.dumps(obj).decode() for obj in objects)
        self._code.set_rendered(text, placeholder, out_of_date, lines, scroll)

    def update_markers(self, *_):
        """
        The problems of the open page are shown in the editors of their files, and what is wrong with the directives of the
        files of the draft (`!include`) where it is: at a directive, or in a part.
        """
        session = self._shown_session()
        markers: Dict[Path, List[SourceIssue]] = {}
        for problem in [] if session is None else self._app.tabs.editor.problems:
            line = session.line_of(problem.obj)
            if line is not None:
                path = session.component_of(problem.obj).path.resolve()
                markers.setdefault(path, []).append(SourceIssue(line, 0, 1, problem.severity, problem.message))
        for errors in [] if session is None else session.include_errors().values():
            for error in errors:
                issue = SourceIssue(error.line, 0, 1, Severity.ERROR, error.describe(self._config_dir))
                markers.setdefault(error.file.resolve(), []).append(issue)
        self._code.set_markers(markers)

"""
The backend of the Files view (`app.files`, port of `gui/qt/widgets/source/file_tree.py`): the folders of the config
directory that hold the files of the device of the active tab, as rows of a tree (`gui/domain/files_view.py` decides
what each shows), the file operations of their context menu (`FileActions`), and the buttons Save, Revert and Deploy
below them (the commands of `app.draftActions`).

- Selecting a file of the draft highlights its objects in the preview (`editor.highlight_component`); a folder or another
  file ends the highlight. Selecting an object in the preview selects its file here, without highlighting it
  (`selectedComponentChanged`).
- Enter or a double click opens a file in the Code view (`app.shell.reveal`), or opens and closes a folder.
- "Add new objects here" in the context menu of a .jsonl file of the draft makes it the target of new objects
  (`editor.set_target_component`); "Edit the part" opens a part tab (`app.tabs.edit_part`).
- Files the plate never uses are hidden unless *Show all files* (a button in the header, remembered in QSettings).
"""

import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from PyQt6.QtCore import QObject, QSettings, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication

from openhasp_config_manager.const import COMMON_FOLDER_NAME
from openhasp_config_manager.gui.domain.file_operations import FilePlan
from openhasp_config_manager.gui.domain.file_tree import scan_file_tree
from openhasp_config_manager.gui.domain.files_view import (
    COPY_PATH,
    DELETE,
    EDIT_PART,
    LEGEND_COLUMN,
    NO_DEVICE_HINT,
    OPEN,
    RENAME,
    SHOW_ALL_TIPS,
    TARGET,
    FileTree,
    legend_rows,
)
from openhasp_config_manager.gui.quick.engine import qml_file
from openhasp_config_manager.gui.quick.files.file_actions import FileActions
from openhasp_config_manager.gui.quick.models import KeyedListModel
from openhasp_config_manager.gui.quick.part import PartBackend
from openhasp_config_manager.gui.quick.shared.follow import ActiveEditor
from openhasp_config_manager.gui.quick.window.menus import DEPLOY, REVERT, SAVE
from openhasp_config_manager.gui.quick.window.tool_windows import HeaderAction

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App

VIEW = "files_dock"
SHOW_ALL_KEY = "files/show_all"
"""The QSettings key of *Show all files*, the same as the widget window's."""
SHOW_ALL, LEGEND = "files.show_all", "files.legend"

BUTTONS = [
    {"id": SAVE, "text": "Save", "icon": "content-save", "tip": "Write the changes of the draft into the .jsonl files"},
    {"id": REVERT, "text": "Revert", "icon": "restore", "tip": "Discard the changes of the draft and load the files again"},
    {
        "id": DEPLOY,
        "text": "Deploy",
        "icon": "upload",
        "tip": "Upload the saved files to the plate, like the deploy command of the CLI. The plate rebuilds its pages, or "
        "restarts if its settings or fonts changed.\nUnsaved changes of the draft are not deployed.",
    },
]
"""The buttons below the tree: commands of `app.draftActions`."""


def moved_path(plan: FilePlan, path: Path) -> Path:
    """:return: where a file is after the plan (the same path if it doesn't move)"""
    resolved = path.resolve()
    for source, target in plan.moves:
        if resolved == source or resolved.is_relative_to(source):
            return target / resolved.relative_to(source)
    return path


class FilesBackend(PartBackend):
    """See the module."""

    name = "files"

    changed = pyqtSignal()
    currentChanged = pyqtSignal()
    # (key of a row): show it, e.g. the file of the object selected in the preview
    revealRequested = pyqtSignal(str, arguments=["key"])

    def __init__(self, app: "App"):
        super().__init__(app)
        self._settings = app.deps.settings or QSettings()
        self.tree = FileTree(show_all=self._settings.value(SHOW_ALL_KEY, False, type=bool))
        self._rows = KeyedListModel(self)
        self._current = ""
        self._legend_shown = False
        # type-ahead: what was typed, and when the last key came
        self._typed = ""
        self._typed_at = 0.0
        self.actions = FileActions(app, followed=self._rescan)

        app.toolWindows.provide(VIEW, qml_file("Ohcm.Files", "FilesView"))
        app.commands.add(SHOW_ALL, lambda: self.setShowAll(not self.tree.show_all), checked=lambda: self.tree.show_all)
        app.commands.add(LEGEND, lambda: self.setLegendShown(not self._legend_shown), checked=lambda: self._legend_shown)
        app.commands.refresh_on(self.changed)
        app.toolWindows.provide_actions(
            VIEW,
            [
                HeaderAction(SHOW_ALL, "eye-off-outline", "Show the files the plate never uses too", checked_icon="eye-outline"),
                HeaderAction(LEGEND, "information-outline", "What the colors and the second column mean"),
            ],
        )
        app.tabs.activeChanged.connect(self._on_active_changed)
        app.tabs.deviceLoaded.connect(self._on_device_loaded)
        self._editor = ActiveEditor(
            app.tabs,
            [("fileStateChanged", self._update_state), ("selectedComponentChanged", self._reveal_component)],
            call_on_switch=False,
            parent=self,
        )
        self._show_active()

    # --- what is shown ---

    def _show_active(self, switched: bool = False):
        """
        Show the files of the device of the active tab (none while it loads or without a tab). After a switch the file
        selected is the tab's: none if it has none (as in the widget window), not the one another tab had selected.
        """
        tab = self.app.tabs.active
        loaded = None if tab is None else tab.loaded
        if loaded is None:
            self.tree.clear()
        else:
            self.tree.set_files(
                loaded.files,
                components={component.path: component.key for component in loaded.components},
                used=loaded.used_files,
                used_variables=loaded.used_variable_files,
                includers=loaded.includers,
                common_path=Path(self.app.config.cfg_root, COMMON_FOLDER_NAME),
            )
            self._set_state()
        # the file the tab had selected: the one it highlights, else the one of its selected object
        editor = self.app.tabs.editor
        key = self.tree.key_of_component(editor.highlighted_component or editor.selected_component)
        if key is not None:
            self.tree.reveal(key)
            self._set_current(key)
        elif switched or self._current not in self.tree.entries:
            self._set_current("")
        self._update_rows()
        self.changed.emit()

    def _on_active_changed(self, *_):
        self._show_active(switched=True)

    def _on_device_loaded(self, name: str, _device):
        tab = self.app.tabs.active
        if tab is not None and tab.name == name:
            self._show_active()

    def _rescan(self, plan: FilePlan):
        """
        A file operation changed the folders: show them at once, before the device is loaded again (if it is). What is
        known of the files moves with them, so a renamed file keeps its row (and stays selected) until the load is done.
        """
        tab = self.app.tabs.active
        if tab is None or tab.loaded is None:
            return
        loaded = tab.loaded

        def moved(path: Path) -> Path:
            return moved_path(plan, path)

        self.tree.set_files(
            scan_file_tree(Path(loaded.device.path)),
            components={moved(component.path): component.key for component in loaded.components},
            used={moved(path): script for path, script in loaded.used_files.items()},
            used_variables={moved(path): names for path, names in loaded.used_variable_files.items()},
            includers={moved(part): [moved(path) for path in paths] for part, paths in loaded.includers.items()},
            common_path=Path(self.app.config.cfg_root, COMMON_FOLDER_NAME),
        )
        current = str(moved(Path(self._current))) if self._current else ""
        self._update_rows()
        self._set_current(current if current in self.tree.entries else "")

    def _set_state(self):
        editor = self.app.tabs.editor
        if editor.session is not None:
            self.tree.set_state(*editor.file_state())

    def _update_state(self):
        if self.tree.shown:
            self._set_state()
            self._update_rows()

    def _update_rows(self):
        self._rows.show(self.tree.rows())
        # its index may have changed
        self.currentChanged.emit()

    def _reveal_component(self, component: Optional[str] = None):
        """Select the file of the object selected in the preview, without highlighting it."""
        key = self.tree.key_of_component(component)
        if key is None:
            return
        self.tree.reveal(key)
        self._update_rows()
        self._set_current(key)
        self.revealRequested.emit(key)

    def _set_current(self, key: str):
        if key != self._current:
            self._current = key
            self.currentChanged.emit()

    # --- QML ---

    @pyqtProperty(QObject, constant=True)
    def rows(self) -> KeyedListModel:
        return self._rows

    @pyqtProperty(str, notify=changed)
    def hint(self) -> str:
        """Why no files show, "" while they do."""
        return "" if self.tree.shown else NO_DEVICE_HINT

    @pyqtProperty(str, notify=currentChanged)
    def current(self) -> str:
        """The key of the selected row, "" for none."""
        return self._current

    @pyqtProperty(int, notify=currentChanged)
    def currentIndex(self) -> int:
        """The row of the selected file or folder, -1 if none is selected or it doesn't show."""
        keys = self._rows.keys()
        return keys.index(self._current) if self._current in keys else -1

    @pyqtProperty(bool, notify=changed)
    def showAll(self) -> bool:
        return self.tree.show_all

    @pyqtProperty(str, notify=changed)
    def showAllTip(self) -> str:
        return SHOW_ALL_TIPS[self.tree.show_all]

    @pyqtProperty(bool, notify=changed)
    def legendShown(self) -> bool:
        return self._legend_shown

    @pyqtProperty("QVariantList", constant=True)
    def legend(self) -> List[Dict[str, Any]]:
        """What the colors mean: sample rows, each with its `text`."""
        return legend_rows()

    @pyqtProperty("QStringList", constant=True)
    def legendColumn(self) -> List[str]:
        """What the second column says."""
        return list(LEGEND_COLUMN)

    @pyqtProperty("QVariantList", constant=True)
    def buttons(self) -> List[Dict[str, str]]:
        """The buttons below the tree: `{id, text, icon, tip}`, commands of `app.commands`."""
        return [dict(button) for button in BUTTONS]

    @pyqtSlot(bool)
    def setShowAll(self, show_all: bool):
        self.tree.show_all = show_all
        self._settings.setValue(SHOW_ALL_KEY, show_all)
        self._update_rows()
        self.changed.emit()

    @pyqtSlot(bool)
    def setLegendShown(self, shown: bool):
        if shown != self._legend_shown:
            self._legend_shown = shown
            self.changed.emit()

    @pyqtSlot(str)
    def select(self, key: str):
        """The user selected a row (a click, the arrows): highlight the objects of its file, or none."""
        if key not in self.tree.entries:
            return
        self._set_current(key)
        if self.app.tabs.editor.session is not None:
            self.app.tabs.editor.highlight_component(self.tree.component_of(key))

    @pyqtSlot(int)
    def selectAt(self, index: int):
        """Select the row at `index` (the arrows, Home, End), kept within the rows."""
        keys = self._rows.keys()
        if keys:
            self.select(keys[max(0, min(index, len(keys) - 1))])

    @pyqtSlot(str)
    def activate(self, key: str):
        """Enter or a double click: open a file as text, or open or close a folder."""
        entry = self.tree.entries.get(key)
        if entry is None:
            return
        if entry.is_folder:
            self.setExpanded(key, not self.tree.is_expanded(key))
        elif entry.path.is_file():
            self.app.shell.reveal(entry.path, 1)

    @pyqtSlot(str, bool)
    def setExpanded(self, key: str, expanded: bool):
        if self.tree.set_expanded(key, expanded):
            self._update_rows()

    @pyqtSlot(str, result=str)
    def stepOut(self, key: str) -> str:
        """The left arrow: close an open folder, else go to the folder of the row. :return: the row to select"""
        entry = self.tree.entries.get(key)
        if entry is None:
            return ""
        if entry.is_folder and self.tree.is_expanded(key):
            self.setExpanded(key, False)
            return key
        return entry.parent or key

    @pyqtSlot(str, result=str)
    def stepIn(self, key: str) -> str:
        """The right arrow: open a closed folder, else go to its first row. :return: the row to select"""
        entry = self.tree.entries.get(key)
        if entry is None or not entry.is_folder:
            return key
        if not self.tree.is_expanded(key):
            self.setExpanded(key, True)
            return key
        shown = self._rows.keys()
        return next((child for child in entry.children if child in shown), key)

    @pyqtSlot(str, result=str)
    def typeAhead(self, text: str) -> str:
        """
        A letter typed in the tree: the next row whose name starts with what was typed in a row (like a list of Qt). :return:
        the row to select, "" for none
        """
        now = time.monotonic()
        if now - self._typed_at > QGuiApplication.styleHints().keyboardInputInterval() / 1000:
            self._typed = ""
        self._typed_at = now
        self._typed += text
        keys = self._rows.keys()
        start = self._current
        if len(self._typed) == 1 and start in keys:
            # a new search goes on after the current row
            start = keys[(keys.index(start) + 1) % len(keys)]
        return self.tree.search(self._typed, start, keys) or ""

    @pyqtSlot(str, result="QVariantList")
    def menu(self, key: str) -> List[Dict[str, Any]]:
        """The entries of the context menu of a row: `{action, text, icon, enabled, reason, checkable, checked, keys, separator}`."""
        if key not in self.tree.entries:
            return []
        return [entry.values() for entry in self.tree.menu(key)]

    @pyqtSlot(str, str)
    def act(self, action: str, key: str):
        """An entry of the context menu of a row (or its key: F2, Delete). Does nothing if it is off for the row."""
        entry = self.tree.entries.get(key)
        if entry is None:
            return
        offered = {item.action: item for item in self.tree.menu(key)}
        if action not in offered or offered[action].reason is not None:
            return
        path = entry.path
        if action == OPEN:
            self.app.shell.reveal(path, 1)
        elif action == EDIT_PART:
            self.app.tabs.edit_part(path)
        elif action == TARGET:
            self.app.tabs.editor.set_target_component(entry.component)
        elif action == COPY_PATH:
            QGuiApplication.clipboard().setText(str(path))
        else:
            self.actions.request(action, path)

    @pyqtSlot(str)
    def rename(self, key: str):
        self.act(RENAME, key)

    @pyqtSlot(str)
    def remove(self, key: str):
        self.act(DELETE, key)

    def shutdown(self):
        self._editor.stop()

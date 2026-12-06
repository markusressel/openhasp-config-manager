"""
The backend of the Code view (`app.code`): the files of the config directory as text, one tab per open file, like the design /
code views of Android Studio: the source (the files as written, with their templates), the rendered JSONL of the file of
the current tab (what its templates make of it), or both side by side. The port of the widget window's `CodeView`,
`SourceEditorWidget`, `FindBar` and `UsagesPopup` (`gui/qt/widgets/source/`); the editor of each file is a `FileEditor`
(`file_editor.py`), and `CodeSync` (`sync.py`) keeps it in step with the draft of the active tab.

The contract with the window (`docs/qt-quick-migration.md`, "Contracts for Phase 2"): `reveal(path, line)` (the shell opens
the view first), `open_file`, `dirty_files`, `open_files`, `external_changes(paths)` (also on `config.changedOnDisk` and
`config.written`), `follow(plan)` after a file operation, and the `editor` section of the state file (`state()`,
`stateChanged`). Saving a tab writes the file, tells `config.wrote` and makes the pages follow (`tabs.reload_files`).
"""

import logging
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Dict, List, Optional, Set

from PyQt6.QtCore import QObject, QSettings, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor

from openhasp_config_manager.gui.domain.gui_state import EditorTab, describe_editor, relative
from openhasp_config_manager.gui.domain.navigation_history import Location, NavigationHistory
from openhasp_config_manager.gui.domain.source.buffers import DiskChange, SourceBuffer, SourceBuffers, read_text
from openhasp_config_manager.gui.domain.source.issues import SourceIssue
from openhasp_config_manager.gui.domain.source.links import include_targets, link_targets, resolve_link, run_targets
from openhasp_config_manager.gui.domain.source.folding import line_starts
from openhasp_config_manager.gui.domain.source.search import SearchQuery
from openhasp_config_manager.gui.domain.source.syntax import Language, language_of
from openhasp_config_manager.gui.domain.variables.unused import UnusedVariables
from openhasp_config_manager.gui.domain.tokens import THEMES, ThemeMode
from openhasp_config_manager.gui.domain.variables.usage_preview import group_by_file, preview_of
from openhasp_config_manager.gui.domain.variables.usages import Usage
from openhasp_config_manager.gui.qtcore.highlighter import SourceHighlighter
from openhasp_config_manager.gui.qtcore.usage_markup import MarkupColors, preview_html, usage_html
from openhasp_config_manager.gui.quick.code.file_editor import FileEditor
from openhasp_config_manager.gui.quick.colors import ColorTexts
from openhasp_config_manager.gui.quick.engine import qml_file
from openhasp_config_manager.gui.quick.models import KeyedListModel
from openhasp_config_manager.gui.quick.part import PartBackend
from openhasp_config_manager.gui.quick.theme import code_font_family
from openhasp_config_manager.gui.quick.window.dialogs import CANCEL, DISCARD, SAVE, SAVE_DISCARD_CANCEL, Button

if TYPE_CHECKING:
    from openhasp_config_manager.gui.domain.file_operations import FilePlan
    from openhasp_config_manager.gui.quick.app import App

log = logging.getLogger(__name__)

VIEW = "jsonl_dock"
RENDERED = "rendered"
"""The mode of the view (`source`, `split`, `rendered`), as the state file says it: the widget window's default."""

# the same keys as the widget window's (`code_view.py`, `code_editor/editor.py`)
MODE_KEY = "code_view/mode"
ORIENTATION_KEY = "code_view/orientation"
WRAP_KEY = "code_view/word_wrap"
VALUES_KEY = "code_view/template_values"
WHITESPACE_KEY = "code_view/whitespace"
FONT_SIZE_KEY = "editor/font_size"
DEFAULT_FONT_SIZE = 10
USAGE_CONTEXT = 6
"""The lines of code shown before and after a usage in its preview, as in the widget window."""
SPLIT_KEY = "code_view/quick_split"
"""The share of the source in Split (the widget window keeps a `QSplitter` state, which QML can't read)."""

PLACEHOLDER = "Double-click a file in the Files tree to edit it here.\nChanges made outside of the app show up automatically."
OUT_OF_DATE_TEXT = "Out of date: the editor has unsaved changes. Save the file to render them."
OVERWRITE = Button(SAVE, "Overwrite", "accept")
EDITABLE = ["undo", "redo", "cut", "copy", "paste", "duplicate"]
"""What the Edit menu does in the text editor while it has the focus: its undo is its own (Spike 2)."""


class CodeViewMode(StrEnum):
    SOURCE = "source"
    SPLIT = "split"
    RENDERED = "rendered"


def _no_find() -> Dict[str, Any]:
    return {"open": False, "text": "", "caseSensitive": False, "wholeWord": False, "regex": False, "invalid": False, "status": ""}


def _matches(editor: FileEditor, text: str) -> str:
    """:return: what the find bar says of a valid search: how many matches there are"""
    if not text:
        return ""
    count = len(editor.search_matches())
    return "No matches" if count == 0 else f"{count} match" + ("" if count == 1 else "es")


def _no_usages() -> Dict[str, Any]:
    return {"shown": False, "title": "", "x": 0, "y": 0, "items": []}


class CodeBackend(PartBackend):
    name = "code"

    stateChanged = pyqtSignal()
    """What the state file says about the editor changed."""
    currentChanged = pyqtSignal()
    modeChanged = pyqtSignal()
    optionsChanged = pyqtSignal()
    statusChanged = pyqtSignal()
    findChanged = pyqtSignal()
    bannerChanged = pyqtSignal()
    renderedChanged = pyqtSignal()
    usagesChanged = pyqtSignal()
    focusRequested = pyqtSignal(str, arguments=["key"])
    """QML gives the focus to the editor of a file."""
    findFocusRequested = pyqtSignal()
    """QML gives the focus to the field of the find bar."""

    def __init__(self, app: "App"):
        super().__init__(app)
        self.config_dir = Path(app.config.cfg_root)
        self._buffers = SourceBuffers()
        self._editors: Dict[Path, FileEditor] = {}
        self._order: List[Path] = []
        self._current: Optional[Path] = None
        # the file opened by selecting an object: replaced by the next one until the user edits it or opens it for real
        self._preview_tab: Optional[Path] = None
        self._banners: Dict[Path, str] = {}
        self._markers: Dict[Path, List[SourceIssue]] = {}
        # resolved path -> the hints and the text they were found in
        self._hints: Dict[Path, UnusedVariables] = {}
        self._history = NavigationHistory()
        self._message = ""
        self._find = _no_find()
        self._usages = _no_usages()
        self._usage_list: List[Usage] = []
        # every row of the list of usages, and the files whose usages are folded away
        self._usage_rows_all: List[Dict[str, Any]] = []
        self._usage_folded: Set[str] = set()
        self._rendered: Dict[str, Any] = {"text": "", "placeholder": "Open a file to see it rendered.", "outOfDate": False}
        self._rendered_selected: List[int] = []
        self._rendered_scroll = False
        self._rendered_highlighter: Optional[SourceHighlighter] = None
        self._model = KeyedListModel(self)
        self._colors = ColorTexts(self)
        self._dark = True
        self.revealed: Optional[tuple] = None
        """The last place `reveal` showed."""

        settings = QSettings()
        mode = settings.value(MODE_KEY, RENDERED)
        self._mode = CodeViewMode(mode) if mode in CodeViewMode._value2member_map_ else CodeViewMode.RENDERED
        self._vertical = settings.value(ORIENTATION_KEY, "horizontal") == "vertical"
        self._wrap = settings.value(WRAP_KEY, False, type=bool)
        self._values = settings.value(VALUES_KEY, False, type=bool)
        self._whitespace = settings.value(WHITESPACE_KEY, False, type=bool)
        self._font_size = settings.value(FONT_SIZE_KEY, DEFAULT_FONT_SIZE, type=int)
        self._split = settings.value(SPLIT_KEY, 0.5, type=float)

        # who provides what the editors know of the draft (set by `CodeSync`)
        self.variables: Callable[[Path], List[str]] = lambda path: []
        self.object_types: Callable[[Path], Dict[str, str]] = lambda path: {}
        self.definitions: Callable[[Path, str], Any] = lambda path, name: None
        self.usages_of: Callable[[Path, str], List[Usage]] = lambda path, name: []
        self.variable_value: Callable[[Path, str], Any] = _no_value
        self.render_text: Callable[[Path, str], Optional[str]] = lambda path, text: None
        self.is_part: Callable[[Path], bool] = app.tabs.is_part_file
        self.ask_new_id: Callable[[int], Optional[int]] = self._ask_new_id

        app.config.changedOnDisk.connect(self.external_changes)
        app.config.written.connect(self.external_changes)
        self.stateChanged.connect(self._update_editable)

        from openhasp_config_manager.gui.quick.code.sync import CodeSync

        self.sync = CodeSync(self, app)
        app.toolWindows.provide(VIEW, qml_file("Ohcm.Code", "CodeView"))

    # --- the contract with the window ---

    def reveal(self, path: Path, line: int) -> None:
        """Show `line` (from 1) of a file of the config directory, in a tab of its own (the source shows)."""
        self.revealed = (Path(path), line)
        self.show_source()
        self.open_file(Path(path), line)

    def dirty_files(self) -> List[Path]:
        """The open files with unsaved text (the window asks about them before it closes)."""
        return [buffer.path for buffer in self._buffers.dirty()]

    def open_files(self) -> List[Path]:
        return list(self._order)

    def external_changes(self, paths: Set[Path]) -> Dict[Path, DiskChange]:
        """Files changed outside of the editor: clean tabs load them again, tabs with changes show a banner."""
        result = self._buffers.on_disk_changed(paths)
        for path, change in result.items():
            editor = self._editors[path]
            if change == DiskChange.RELOADED:
                editor.set_text(self._buffers.get(path).text)
                self._apply_hints(path)
            elif change == DiskChange.CONFLICT:
                self._banners[path] = (
                    "This file was deleted on disk. Saving writes it again."
                    if read_text(path) is None
                    else "This file changed on disk, and you have unsaved changes here."
                )
                self.bannerChanged.emit()
            elif change == DiskChange.DELETED:
                self._remove_tab(path)
                continue
        if any(change != DiskChange.NONE for change in result.values()):
            self._changed()
        return result

    def follow(self, plan: "FilePlan") -> None:
        """A file operation renamed, moved or deleted files: their tabs follow."""
        for path in list(self._order):
            for source, target in plan.moves:
                source = source.resolve()
                if path == source or path.is_relative_to(source):
                    self.close_tab(path, ask=False)
                    self.open_file(Path(target) / path.relative_to(source) if path != source else Path(target), focus=False)
            if any(path == deleted.resolve() or path.is_relative_to(deleted.resolve()) for deleted in plan.deletes):
                self.close_tab(path, ask=False)
        self.external_changes({path.resolve() for path in plan.edits})

    def state(self) -> Dict[str, Any]:
        """The `editor` section of the state file (`describe_editor`), as the widget window writes it."""
        tabs = []
        for path in self._order:
            buffer = self._buffers.get(path)
            line, column = self._editors[path].cursor_line_column
            tabs.append(EditorTab(path, buffer.is_dirty, buffer.conflict, line, column))
        return describe_editor(self._mode.value, tabs, self._current, self.config_dir)

    @pyqtSlot(str)
    def edit(self, action: str) -> None:
        editor = self.current_editor
        if editor is None:
            return
        if action == "duplicate":
            editor.duplicate_lines()
        elif action in ("undo", "redo", "cut", "copy", "paste"):
            getattr(editor, action)()

    def _update_editable(self):
        self.set_editable(EDITABLE if self._current is not None else [])

    def shutdown(self) -> None:
        self.sync.stop()
        for editor in self._editors.values():
            editor.hide_hover()
            editor.shutdown()

    # --- files ---

    @property
    def current_file(self) -> Optional[Path]:
        return self._current

    @property
    def current_editor(self) -> Optional[FileEditor]:
        return None if self._current is None else self._editors.get(self._current)

    def editor_of(self, path: Path) -> Optional[FileEditor]:
        return self._editors.get(Path(path).resolve())

    def buffer_of(self, path: Path) -> Optional[SourceBuffer]:
        return self._buffers.get(Path(path))

    def open_file(
        self,
        path: Path,
        line: Optional[int] = None,
        column: int = 0,
        focus: bool = True,
        preview: bool = False,
        history: bool = True,
    ) -> bool:
        """
        Show a file in its tab (a new one if it is not open), at a line (from 1).
        :param preview: a tab that the next preview replaces, unless it was edited
        :param history: whether going back leads to the place the cursor was at, unless this is a preview or doesn't focus
        :return: whether it is shown (not if it can't be read)
        """
        path = Path(path).resolve()
        if history and focus and not preview:
            self._record_jump(path, line)
        if path not in self._editors:
            try:
                buffer = self._buffers.open(path)
            except (OSError, UnicodeDecodeError) as ex:
                log.warning(f"Can't open {path}: {ex}")
                self.app.status.failed.emit(f"Opening {path.name}", str(ex))
                return False
            self._add_editor(buffer, replace_preview=preview)
            self._preview_tab = path if preview else self._preview_tab
        elif not preview and self._preview_tab == path:
            self._preview_tab = None
        self._set_current(path)
        editor = self._editors[path]
        if line is not None:
            editor.go_to(line, column)
        if focus:
            self.focusRequested.emit(str(path))
        self._changed()
        return True

    @pyqtSlot(str)
    def openPath(self, path: str):
        """QML: open a file (e.g. a reference of the rendered view)."""
        self.open_file(Path(path))

    def _add_editor(self, buffer: SourceBuffer, replace_preview: bool):
        if replace_preview and self._preview_tab in self._editors and self._preview_tab not in self.dirty_files():
            self._remove_tab(self._preview_tab)
        path = buffer.path
        editor = FileEditor(buffer, language_of(path), parent=self, background=self.app.deps.background)
        editor.dark = self._dark
        sources = editor.sources
        sources.variables = lambda path=path: self.variables(path)
        sources.include_paths = lambda: include_targets(self.config_dir.resolve())
        sources.object_types = lambda path=path: self.object_types(path)
        sources.run_targets = lambda path=path: run_targets(self.config_dir.resolve(), path)
        editor.set_definition_finder(lambda name, path=path: self.definitions(path, name))
        editor.set_value_source(
            lambda name, path=path: self.variable_value(path, name), lambda text, path=path: self.render_text(path, text)
        )
        editor.set_show_values(self._values)
        editor.set_show_whitespace(self._whitespace)
        editor.set_app_markers(self._markers.get(path, []))
        editor.is_part = lambda path=path: self.is_part(path)
        editor.edited.connect(lambda path=path: self._on_edited(path))
        editor.saveRequested.connect(lambda path=path: self.save(path))
        editor.findRequested.connect(self.openFind)
        editor.issuesChanged.connect(self._update_status)
        editor.cursorMoved.connect(self._on_cursor_moved)
        editor.renameRequested.connect(lambda path=path: self.rename_id(path))
        editor.editPartRequested.connect(lambda path=path: self.app.tabs.edit_part(path))
        editor.linkRequested.connect(lambda target, path=path: self._open_link(path, target))
        editor.includeRequested.connect(self._open_include)
        editor.definitionRequested.connect(lambda name, path=path: self._open_definition(path, name))
        editor.usagesRequested.connect(lambda name, x, y, path=path: self._show_usages(path, name, x, y))
        editor.backRequested.connect(self.goBack)
        editor.forwardRequested.connect(self.goForward)
        editor.cursorObjectChanged.connect(lambda index, path=path: self.sync.object_at_cursor(path, index))
        self._editors[path] = editor
        self._order.append(path)
        self._apply_hints(path)
        self._update_model()

    def close_tab(self, path: Path, ask: bool = True) -> bool:
        """:return: whether the tab was closed (not if the user cancels)"""
        path = Path(path).resolve()
        buffer = self._buffers.get(path)
        if buffer is None:
            return True
        if ask and buffer.is_dirty and not self._confirm_discard(buffer):
            return False
        self._remove_tab(path)
        return True

    def close_all(self, ask: bool = True) -> bool:
        return all(self.close_tab(path, ask) for path in list(self._order))

    @pyqtSlot(str)
    def close(self, key: str):
        """QML: the close button of a tab (or a middle click)."""
        self.close_tab(Path(key))

    def _remove_tab(self, path: Path):
        editor = self._editors.pop(path, None)
        if editor is None:
            return
        index = self._order.index(path)
        self._order.remove(path)
        editor.hide_hover()
        editor.hide_completion()
        editor.shutdown()
        self._buffers.close(path)
        self._banners.pop(path, None)
        if self._preview_tab == path:
            self._preview_tab = None
        if self._current == path:
            self._set_current(self._order[min(index, len(self._order) - 1)] if self._order else None)
        self._update_model()
        # the item that shows it goes with its row; the editor after it
        editor.deleteLater()
        self._changed()

    def _confirm_discard(self, buffer: SourceBuffer) -> bool:
        answer = self.app.asker.ask(
            "Unsaved changes", f"{buffer.path.name} has changes that are not saved.", SAVE_DISCARD_CANCEL
        )
        if answer == SAVE:
            return self.save(buffer.path)
        return answer == DISCARD

    @pyqtSlot(str)
    def activate(self, key: str):
        """QML: a tab was clicked."""
        path = Path(key)
        if path in self._editors:
            self._set_current(path)
            self.focusRequested.emit(key)
            self._changed()

    @pyqtSlot(int, int)
    def move(self, source: int, target: int):
        """QML: a tab was dragged to another place."""
        if 0 <= source < len(self._order) and 0 <= target < len(self._order) and source != target:
            self._order.insert(target, self._order.pop(source))
            self._update_model()
            self._changed()

    def _set_current(self, path: Optional[Path]):
        if path == self._current:
            return
        previous = self.current_editor
        if previous is not None:
            previous.hide_hover()
            previous.hide_completion()
            if self._find["open"]:
                previous.set_search(SearchQuery(""))
        self._current = path
        if self._find["open"]:
            self._search()
        self._update_model()
        self.currentChanged.emit()
        self.bannerChanged.emit()
        self._update_status()

    @pyqtProperty(QObject, constant=True)
    def files(self) -> KeyedListModel:
        """The tabs: `title`, `tooltip`, `dirty`, `conflict`, `current` per file (the key is its path)."""
        return self._model

    def _update_model(self):
        self._model.show(
            [
                (
                    str(path),
                    {
                        "title": path.name,
                        "tooltip": self._relative(path),
                        "dirty": self._buffers.get(path).is_dirty,
                        "conflict": self._buffers.get(path).conflict,
                        "current": path == self._current,
                        "preview": path == self._preview_tab,
                    },
                )
                for path in self._order
            ]
        )

    @pyqtProperty(str, notify=currentChanged)
    def current(self) -> str:
        return "" if self._current is None else str(self._current)

    @pyqtProperty(bool, notify=currentChanged)
    def hasFiles(self) -> bool:
        return bool(self._order)

    @pyqtSlot(str, result=QObject)
    def editorOf(self, key: str) -> Optional[FileEditor]:
        """QML: the editor of the tab of a file."""
        return self._editors.get(Path(key))

    @pyqtProperty(str, constant=True)
    def placeholder(self) -> str:
        return PLACEHOLDER

    @pyqtProperty(QObject, constant=True)
    def colors(self) -> ColorTexts:
        """The `colors` of the color picker of a color string (Ctrl+click)."""
        return self._colors

    # --- saving ---

    @pyqtSlot()
    def saveCurrent(self):
        self.save()

    def save(self, path: Optional[Path] = None) -> bool:
        """
        Write a file (the current one by default): `config.wrote`, then the pages follow it (`tabs.reload_files`), like after
        a change on disk by someone else. Asks first if it changed on disk since the editor read it.
        :return: whether the file was written
        """
        path = Path(path).resolve() if path is not None else self._current
        buffer = None if path is None else self._buffers.get(path)
        if buffer is None:
            return False
        if buffer.conflict or read_text(buffer.path) != buffer.disk_text:
            answer = self.app.asker.ask(
                "Overwrite file?",
                f"{path.name} changed on disk since it was opened here. Saving overwrites those changes.",
                (OVERWRITE, Button(CANCEL, "Cancel", "reject")),
            )
            if answer != SAVE or self._buffers.get(path) is not buffer:
                return False
        try:
            text = buffer.save()
        except OSError as ex:
            self.app.asker.tell("Save failed", f"{buffer.path}: {ex}")
            return False
        self._banners.pop(buffer.path, None)
        self.bannerChanged.emit()
        self.app.config.wrote(buffer.path, text)
        self.app.status.succeeded.emit(f"Saved {buffer.path.name}")
        self.app.tabs.reload_files({buffer.path})
        self._changed()
        return True

    def save_all(self) -> bool:
        return all(self.save(buffer.path) for buffer in self._buffers.dirty())

    # --- changes on disk: the banner of a tab ---

    @pyqtProperty("QVariantMap", notify=bannerChanged)
    def banner(self) -> Dict[str, Any]:
        """The banner of the current tab: `shown`, `text`."""
        text = "" if self._current is None else self._banners.get(self._current, "")
        return {"shown": bool(text), "text": text}

    def banner_of(self, path: Path) -> Optional[str]:
        return self._banners.get(Path(path).resolve())

    @pyqtSlot()
    def reloadCurrent(self):
        if self._current is not None:
            self.reload(self._current)

    @pyqtSlot()
    def keepCurrent(self):
        if self._current is not None:
            self.keep_mine(self._current)

    def reload(self, path: Path):
        """Discard the changes of a tab and load the file as it is on disk."""
        buffer = self._buffers.get(path)
        if buffer is not None:
            buffer.reload()
            self._editors[buffer.path].set_text(buffer.text)
            self._apply_hints(buffer.path)
            self._banners.pop(buffer.path, None)
            self.bannerChanged.emit()
            self._changed()

    def keep_mine(self, path: Path):
        """Keep the text of a tab over the file: saving overwrites it."""
        buffer = self._buffers.get(path)
        if buffer is not None:
            buffer.keep_mine()
            self._banners.pop(buffer.path, None)
            self.bannerChanged.emit()
            self._changed()

    # --- markers and hints ---

    def set_markers(self, markers: Dict[Path, List[SourceIssue]]):
        """The problems the app found, per file (resolved paths), shown in the editors of those files."""
        self._markers = markers
        for path, editor in self._editors.items():
            editor.set_app_markers(markers.get(path, []))

    def set_hints(self, hints: Dict[Path, UnusedVariables]):
        """Things worth knowing about lines of files (unused variables), shown while the text is the one they were found in."""
        self._hints = hints
        for path in self._editors:
            self._apply_hints(path)

    def _apply_hints(self, path: Path):
        hints = self._hints.get(path)
        buffer = self._buffers.get(path)
        shown = hints is not None and buffer is not None and buffer.text == hints.content
        self._editors[path].set_hints(hints.issues if shown else [])

    # --- the view: mode and options ---

    @pyqtProperty(str, notify=modeChanged)
    def mode(self) -> str:
        return self._mode.value

    @property
    def shows_source(self) -> bool:
        return self._mode != CodeViewMode.RENDERED

    @pyqtSlot(str)
    def setMode(self, mode: str):
        new = CodeViewMode(mode)
        QSettings().setValue(MODE_KEY, new.value)
        if new != self._mode:
            self._mode = new
            self.modeChanged.emit()
            self._changed()

    def show_source(self):
        """Make the source visible (next to the rendered view if that is shown)."""
        if self._mode == CodeViewMode.RENDERED:
            self.setMode(CodeViewMode.SPLIT.value)

    @pyqtProperty(bool, notify=optionsChanged)
    def vertical(self) -> bool:
        """Split: the source above the rendered view (else side by side)."""
        return self._vertical

    @pyqtSlot()
    def toggleOrientation(self):
        self._vertical = not self._vertical
        QSettings().setValue(ORIENTATION_KEY, "vertical" if self._vertical else "horizontal")
        self.optionsChanged.emit()

    @pyqtProperty(float, notify=optionsChanged)
    def split(self) -> float:
        """The share of the source in Split."""
        return self._split

    @pyqtSlot(float)
    def setSplit(self, share: float):
        share = min(max(share, 0.1), 0.9)
        if share != self._split:
            self._split = share
            QSettings().setValue(SPLIT_KEY, share)
            self.optionsChanged.emit()

    @pyqtProperty(bool, notify=optionsChanged)
    def wordWrap(self) -> bool:
        return self._wrap

    @pyqtSlot(bool)
    def setWordWrap(self, wrap: bool):
        self._wrap = wrap
        QSettings().setValue(WRAP_KEY, wrap)
        self.optionsChanged.emit()

    @pyqtProperty(bool, notify=optionsChanged)
    def showWhitespace(self) -> bool:
        return self._whitespace

    @pyqtSlot(bool)
    def setShowWhitespace(self, show: bool):
        self._whitespace = show
        QSettings().setValue(WHITESPACE_KEY, show)
        for editor in self._editors.values():
            editor.set_show_whitespace(show)
        self.optionsChanged.emit()

    @pyqtProperty(bool, notify=optionsChanged)
    def templateValues(self) -> bool:
        return self._values

    @pyqtSlot(bool)
    def setTemplateValues(self, show: bool):
        self._values = show
        QSettings().setValue(VALUES_KEY, show)
        for editor in self._editors.values():
            editor.set_show_values(show)
        self.optionsChanged.emit()

    @pyqtProperty(int, notify=optionsChanged)
    def fontSize(self) -> int:
        """The point size of the text (Ctrl+wheel zooms; the same setting as the widget editor's)."""
        return self._font_size

    @pyqtProperty(str, constant=True)
    def fontFamily(self) -> str:
        return code_font_family()

    @pyqtSlot(int)
    def zoom(self, delta: int):
        size = max(6, min(32, self._font_size + delta))
        if size != self._font_size:
            self._font_size = size
            QSettings().setValue(FONT_SIZE_KEY, size)
            self.optionsChanged.emit()

    @pyqtSlot()
    def resetZoom(self):
        self.zoom(DEFAULT_FONT_SIZE - self._font_size)

    @pyqtSlot(bool)
    def setDark(self, dark: bool):
        """QML: the theme. The editors load their text again with the new colors."""
        self._dark = dark
        for editor in self._editors.values():
            editor.dark = dark

    # --- the status line ---

    @pyqtProperty(str, notify=statusChanged)
    def status(self) -> str:
        """Ln, Col, the language and the problems of the current tab, or a message (until the cursor moves)."""
        if self._message:
            return self._message
        editor = self.current_editor
        if editor is None:
            return ""
        line, column = editor.cursor_line_column
        issues = len(editor.issues)
        return f"Ln {line}, Col {column}  ·  {editor.language.value.upper()}" + (f"  ·  {issues} problem(s)" if issues else "")

    def show_message(self, text: str):
        """Say something in the status line (until the cursor moves)."""
        self._message = text
        self.statusChanged.emit()

    def _update_status(self):
        self.statusChanged.emit()

    def _on_cursor_moved(self):
        self._message = ""
        self.statusChanged.emit()
        self._changed()

    # --- the find bar ---

    @pyqtProperty("QVariantMap", notify=findChanged)
    def find(self) -> Dict[str, Any]:
        """The find bar: `open`, `text`, `caseSensitive`, `wholeWord`, `regex`, `invalid`, `status`."""
        return self._find

    @pyqtSlot()
    def openFind(self):
        """Ctrl+F: the bar opens with the selected word (if it is one) and takes the focus."""
        editor = self.current_editor
        if editor is None:
            return
        selected = editor.selected_text()
        if selected and " " not in selected and "\n" not in selected:
            self._find["text"] = selected
        self._find["open"] = True
        self._search()
        self.findFocusRequested.emit()

    @pyqtSlot()
    def closeFind(self):
        """Esc: the marks go, the editor gets the focus back."""
        self._find = {**self._find, "open": False, "status": "", "invalid": False}
        editor = self.current_editor
        if editor is not None:
            editor.set_search(SearchQuery(""))
            self.focusRequested.emit(str(editor.path))
        self.findChanged.emit()

    @pyqtSlot(str, bool, bool, bool)
    def setFind(self, text: str, case_sensitive: bool, whole_word: bool, regex: bool):
        self._find.update(text=text, caseSensitive=case_sensitive, wholeWord=whole_word, regex=regex)
        self._search()

    def _search(self):
        editor = self.current_editor
        if editor is None:
            return
        find = self._find
        valid = editor.set_search(SearchQuery(find["text"], find["caseSensitive"], find["wholeWord"], find["regex"]))
        self._find = {**find, "invalid": not valid, "status": "Invalid expression" if not valid else _matches(editor, find["text"])}
        self.findChanged.emit()

    @pyqtSlot(bool)
    def findStep(self, forward: bool):
        editor = self.current_editor
        if editor is None or not self._find["text"]:
            return
        editor.find_next(forward)
        self._find = {**self._find, "status": _matches(editor, self._find["text"])}
        self.findChanged.emit()

    @pyqtSlot(str)
    def replaceOne(self, replacement: str):
        editor = self.current_editor
        if editor is not None:
            editor.replace_current(replacement)

    @pyqtSlot(str)
    def replaceAll(self, replacement: str):
        editor = self.current_editor
        if editor is not None:
            count = editor.replace_all(replacement)
            self._find = {**self._find, "status": f"Replaced {count}"}
            self.findChanged.emit()

    # --- the rendered view ---

    @pyqtProperty("QVariantMap", notify=renderedChanged)
    def rendered(self) -> Dict[str, Any]:
        """
        The rendered JSONL of the file of the current tab: `text`, `placeholder`, `outOfDate`, `selected` (the positions of
        the lines of the selected objects) and `scroll` (whether the view scrolls to the first of them: the selection changed).
        """
        starts = line_starts(self._rendered["text"])
        selected = [starts[line] for line in self._rendered_selected if 0 <= line < len(starts)]
        return {**self._rendered, "selected": selected, "scroll": self._rendered_scroll}

    def set_rendered(self, text: str, placeholder: str, out_of_date: bool, selected: List[int], scroll: bool = False):
        new = {"text": text, "placeholder": placeholder, "outOfDate": out_of_date}
        if new != self._rendered or selected != self._rendered_selected or (scroll and selected):
            self._rendered = new
            self._rendered_selected = list(selected)
            self._rendered_scroll = scroll and bool(selected)
            self.renderedChanged.emit()

    @pyqtSlot(QObject)
    def highlightRendered(self, edit: QObject):
        """QML: colors the `TextEdit` of the rendered view as JSONL; called before it gets its text (Spike 1)."""
        if self._rendered_highlighter is not None:
            self._rendered_highlighter.setDocument(None)
        document = edit.property("textDocument").textDocument()
        self._rendered_highlighter = SourceHighlighter(document, Language.JSONL, self._dark)

    @pyqtProperty(str, constant=True)
    def outOfDateText(self) -> str:
        return OUT_OF_DATE_TEXT

    # --- jumps ---

    @property
    def location(self) -> Optional[Location]:
        """:return: where the cursor is"""
        editor = self.current_editor
        return None if editor is None else Location(self._current, *editor.cursor_line_column)

    @pyqtSlot()
    def goBack(self):
        """The "back" button of the mouse: return to the place the last jump came from."""
        self._go(self._history.back)

    @pyqtSlot()
    def goForward(self):
        self._go(self._history.forward)

    def _go(self, step: Callable):
        current = self.location
        if current is None:
            return
        target = step(current, lambda location: location.path.is_file())
        if target is not None:
            self.open_file(target.path, target.line, target.column - 1, history=False)

    def _record_jump(self, path: Path, line: Optional[int]):
        origin = self.location
        if origin is not None and (origin.path != path or (line is not None and origin.line != line)):
            self._history.jumped(origin)

    def _open_link(self, path: Path, target: str):
        """Ctrl+click on `L:/pages.jsonl`: open the file with that name on the plate."""
        config_dir = self.config_dir.resolve()
        found = resolve_link(target, link_targets(config_dir), config_dir, path)
        if found is None:
            self.show_message(f"No file in the config directory is L:/{target} on the plate")
            return
        self.open_file(found)

    def _open_include(self, target: str):
        """Ctrl+click on the path of an `!include`: open the part."""
        found = Path(self.config_dir, target)
        if not found.is_file():
            self.show_message(f"The file to include doesn't exist: {target}")
            return
        self.open_file(found)

    def _open_definition(self, path: Path, name: str):
        """Ctrl+click on a variable of a template: open the file that defines it, at its line."""
        found = self.definitions(path, name)
        if found is None:
            self.show_message(f"The definition of {name} was not found")
            return
        self.open_file(found.path, found.line, found.column)

    # --- usages ---

    @pyqtProperty("QVariantMap", notify=usagesChanged)
    def usages(self) -> Dict[str, Any]:
        """
        The places a variable is used, to choose one (Ctrl+click on its key): `shown`, `title`, where (`x`, `y`, in the text
        of the current editor) and `items` (`file`, `position`, `code`, `preview`: the lines around it, `previewLine`).
        """
        return self._usages

    def _show_usages(self, path: Path, name: str, x: float, y: float):
        """Ctrl+click on the key of a variable: open where it is used, or let the user choose if that is more than one place."""
        usages = self.usages_of(path, name)
        if not usages:
            self.show_message(f"{name} is not used")
        elif len(usages) == 1:
            self._open_usage(usages[0])
        else:
            self._usage_rows_all = self._usage_rows(usages)
            self._usage_folded = set()
            self._usages = {
                "shown": True,
                "title": f"Usages of {name}",
                "x": round(x),
                "y": round(y),
                "items": self._usage_rows_all,
            }
            self.usagesChanged.emit()

    def _usage_rows(self, usages: List[Usage]) -> List[Dict[str, Any]]:
        """
        The rows of the list of usages, grouped by file as in the widget window: a row of each file (`header`, its name
        and how many usages it has) above its usages (`index`, which `chooseUsage` takes, the line with the usage marked
        and the lines around it, numbered from `firstLine`, in the syntax colors).
        """
        theme = THEMES[ThemeMode.DARK if self._dark else ThemeMode.LIGHT]
        colors = MarkupColors.of(
            QColor(theme.text), QColor(theme.text_muted), QColor(theme.accent), QColor(theme.sunken), self._dark
        )
        self._usage_list = []
        rows: List[Dict[str, Any]] = []
        for path, in_file in group_by_file(list(usages)).items():
            lines = (read_text(path) or "").split("\n")
            language = language_of(path)
            rows.append(
                {"header": True, "index": -1, "text": f"{self._relative(path)}  ({len(in_file)})", "code": "",
                 "preview": "", "previewLine": 0, "firstLine": 0, "file": str(path), "folded": False}
            )
            for usage in in_file:
                line = lines[usage.line - 1] if 0 < usage.line <= len(lines) else ""
                preview = preview_of(usage, lines, context=USAGE_CONTEXT)
                rows.append(
                    {
                        "header": False,
                        "index": len(self._usage_list),
                        "text": f"{self._relative(path)}:{usage.line}:{usage.column + 1}",
                        "code": usage_html(usage, line, language, colors),
                        "preview": preview_html(preview, language, colors),
                        "previewLine": preview.index,
                        "firstLine": preview.first_line,
                        "file": str(path),
                    }
                )
                self._usage_list.append(usage)
        return rows

    @pyqtSlot(int)
    def toggleUsagesFile(self, row: int):
        """A click on the row of a file folds its usages away, or shows them again (activating a file in the widget window)."""
        items = self._usages["items"]
        if not 0 <= row < len(items) or not items[row]["header"]:
            return
        self._usage_folded ^= {items[row]["file"]}
        folded = self._usage_folded
        shown = [
            {**item, "folded": item["file"] in folded} if item["header"] else item
            for item in self._usage_rows_all
            if item["header"] or item["file"] not in folded
        ]
        self._usages = {**self._usages, "items": shown}
        self.usagesChanged.emit()

    @pyqtSlot(int)
    def chooseUsage(self, index: int):
        if 0 <= index < len(self._usage_list):
            usage = self._usage_list[index]
            self.closeUsages()
            self._open_usage(usage)

    @pyqtSlot()
    def closeUsages(self):
        """Esc, a press outside or a choice: the card goes, and the text it was opened from gets the focus back."""
        if self._usages["shown"]:
            self._usages = _no_usages()
            self._usage_list = []
            self._usage_rows_all = []
            self.usagesChanged.emit()
            if self._current is not None:
                self.focusRequested.emit(str(self._current))

    def _open_usage(self, usage: Usage):
        self.open_file(usage.path, usage.line, usage.column)

    # --- rename ---

    @pyqtSlot()
    def renameCurrent(self):
        if self._current is not None:
            self.rename_id(self._current)

    def rename_id(self, path: Path):
        editor = self._editors[path]
        current = editor.object_id
        if current is None:
            self.show_message("Put the cursor in an object with a plain number as id to rename it.")
            return
        new_id = self.ask_new_id(current)
        if new_id is None or new_id == current or self._editors.get(path) is not editor:
            return
        error = editor.rename_id(new_id)
        self.show_message(error or f"Renamed id {current} to {new_id}")

    def _ask_new_id(self, current: int) -> Optional[int]:
        answer = self.app.asker.ask_text(
            "Rename id", "New id of the object (and the parentid of its children), 0 to 254:", str(current)
        )
        if answer is None:
            return None
        try:
            value = int(answer.strip())
        except ValueError:
            self.show_message(f"Not an id: {answer}")
            return None
        if not 0 <= value <= 254:
            self.show_message(f"An id is from 0 to 254, not {value}")
            return None
        return value

    @pyqtSlot(result=bool)
    def currentIsPart(self) -> bool:
        """QML: whether the context menu offers "Edit the part"."""
        return self._current is not None and self.is_part(self._current)

    @pyqtSlot()
    def editPart(self):
        if self._current is not None:
            self.app.tabs.edit_part(self._current)

    # --- internals ---

    def _relative(self, path: Path) -> str:
        try:
            return path.relative_to(self.config_dir.resolve()).as_posix()
        except ValueError:
            return str(path)

    def _on_edited(self, path: Path):
        if self._preview_tab == path:
            self._preview_tab = None
        self._apply_hints(path)
        self._update_model()
        self._changed()

    def _changed(self):
        """The tabs, the current one or a dirty state changed: QML, the state file and the remembered tabs follow."""
        self._update_model()
        self._update_status()
        self.stateChanged.emit()

    def relative(self, path: Path) -> str:
        return relative(path, self.config_dir)


def _no_value(path: Path, name: str):
    raise KeyError(name)

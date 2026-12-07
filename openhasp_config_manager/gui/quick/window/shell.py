"""
The shell of the window in Qt Quick (`app.shell`): what the window does around its parts.

- The commands of the menus (`menus.py`): File, Edit, Page, Plate, View and Help are registered with `app.commands`
  here (Save, Revert and Deploy by `DraftActions`, the tool windows by `ToolWindows`), with their keys. The page, mode, plate and undo entries act on the editor of the active tab (`app.tabs.editor`), zoom on the
  preview (`app.preview.edit`).
- The Edit menu goes to the part with the focus: each part's QML root is a `PartScope { part: "<name>" }`, which calls
  `setFocusPart(name)` when it gets the focus (the last part keeps it while a menu has the focus). An action of
  `EDIT_IDS` goes to that part's `edit(action)` if it lists it in `editable`; undo and redo otherwise go to the editor of
  the active tab, and copy, paste, duplicate and remove to nothing. `UndoKeys` (`keys.py`) gives Undo and Redo to the
  window also while a text field has the focus.
- The Properties view follows the edit mode of the active editor (open in Edit mode, closed in Interact mode, also when
  another tab becomes the active one); closing it doesn't leave Edit mode.
- `reveal(path, line)`: opens the Code view and shows the line there (`app.code.reveal`).
- *File > Open config directory…* and *Open recent* (`open_directory`): a folder that is no config directory is refused,
  unsaved drafts are asked about like when closing, then `app.config.switch_to` replaces the window.
- Closing: `closeAllowed()` asks about unsaved drafts (and text of the code editor); with a question of the window open
  it answers that one first and closes once its code has gone on. `quit_discarding_drafts()` (SIGINT, SIGTERM) closes
  without asking. `shutdown()` ends the parts (their `shutdown()`), remembers the size of the window, and stops
  listening; `App.shutdown` calls it before it stops the shared backends.
- Errors that no code caught (`errors.py`) go to the status bar (`app.status.failed`).
- *Help > Keyboard shortcuts* shows `keys` (the keys of the menus and of the preview) in a popover under the menu bar,
  *Help > About* shows `about` (`gui/domain/about.py`) in one.
"""

import logging
from dataclasses import asdict
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from PyQt6.QtCore import PYQT_VERSION_STR, QObject, QTimer, QUrl, pyqtProperty, pyqtSignal, pyqtSlot, qVersion
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQuick import QQuickWindow

from openhasp_config_manager.gui.domain.about import about
from openhasp_config_manager.gui.domain.config_dirs import config_dir_problem
from openhasp_config_manager.gui.domain.tokens import ThemeMode
from openhasp_config_manager.gui.quick import errors
from openhasp_config_manager.gui.quick.part import PartBackend
from openhasp_config_manager.gui.quick.shared.editor_state import EditorState
from openhasp_config_manager.gui.quick.shared.follow import ActiveEditor
from openhasp_config_manager.gui.quick.theme import Theme
from openhasp_config_manager.gui.quick.window import geometry
from openhasp_config_manager.gui.quick.window.dialogs import DISCARD, DISCARD_CANCEL
from openhasp_config_manager.gui.quick.window.keys import UndoKeys
from openhasp_config_manager.gui.quick.window.menus import (
    EDIT_IDS,
    ABOUT,
    EDIT_MODE,
    KEYS,
    OPEN_DIR,
    PAGE_NEXT,
    PAGE_PREVIOUS,
    PLATE_CLEAR,
    PLATE_LIVE,
    PLATE_RESTORE,
    QUIT,
    RECENT_PREFIX,
    RELOAD,
    RESET_INTERACTIONS,
    SNAP,
    THEME_DARK,
    THEME_LIGHT,
    UI_ZOOM_IN,
    UI_ZOOM_OUT,
    UI_ZOOM_RESET,
    ZOOM_FIT,
    ZOOM_IN,
    ZOOM_OUT,
    flat,
    native,
    window_menus,
)

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App

log = logging.getLogger(__name__)

TITLE = "openhasp-config-manager"
ICON = Path(__file__).parents[2] / "icon.svg"
"""The icon of the app (the one of its windows, `cli/gui.py`), for *Help > About*."""
PROPERTIES = "properties_dock"
CODE = "jsonl_dock"
DEFAULT_FOCUS = "preview"
"""The part the Edit menu goes to until another one had the focus."""

# keys of the preview that are no entries of the menus (it handles them while it has the focus), for the keys popover
PREVIEW_KEYS = (
    ("PgUp, PgDown", "Previous, next page"),
    ("Arrows", "Nudge the selected objects by a pixel"),
    ("Shift+Arrows", "Nudge them further"),
)
HELP_KEYS = (("Shift+F1", "Explain the property of the field with the focus (Properties)"),)
EDIT_NOTE = (
    "Copy, Paste, Duplicate and Remove are for the part that has the focus (the preview: the selected objects). "
    "In a text field the keys edit its text; Undo and Redo always undo the draft (or the code editor's text)."
)

# the signals of the editor of the active tab that can change what an entry of the menus does
EDITOR_SIGNALS = (
    "pageChanged",
    "modeChanged",
    "snapChanged",
    "selectionChanged",
    "undoChanged",
    "busyChanged",
    "dirtyChanged",
    "plateChanged",
)


class Shell(QObject):
    """See the module."""

    titleChanged = pyqtSignal()
    focusPartChanged = pyqtSignal()
    closeRequested = pyqtSignal()
    """QML closes the window (which asks `closeAllowed`)."""
    keysRequested = pyqtSignal()
    """QML opens the popover of the keys."""
    aboutRequested = pyqtSignal()
    """QML opens the popover of *Help > About*."""

    def __init__(self, app: "App", parts: List[PartBackend], parent: Optional[QObject] = None):
        super().__init__(parent if parent is not None else app)
        self.app = app
        self.parts: Dict[str, PartBackend] = {part.name: part for part in parts}
        self.window: Optional[QQuickWindow] = None
        self.theme: Optional[Theme] = None
        self._focus = DEFAULT_FOCUS
        self._title = TITLE
        self._discard_drafts = False
        self._shut_down = False
        self._plate: Optional[QObject] = None
        self.undo_keys = UndoKeys(self)

        commands = app.commands
        self._register_commands()
        commands.set_menus(window_menus(app.toolWindows.menu_views(), app.deps.recent_dirs))
        commands.refresh_on(app.tabs.activeChanged)
        commands.refresh_on(app.drafts.changed)
        commands.refresh_on(app.config.stateChanged)
        commands.refresh_on(self.focusPartChanged)
        for part in parts:
            commands.refresh_on(part.editableChanged)
        commands.refresh_on(app.preview.fitsChanged)

        self._follow = ActiveEditor(
            app.tabs, [(name, self._on_editor_changed) for name in EDITOR_SIGNALS], call_on_switch=False, parent=self
        )
        self._follow_mode = ActiveEditor(app.tabs, [("modeChanged", self._sync_properties)], parent=self)
        app.tabs.activeChanged.connect(self._on_editor_changed)
        app.tabs.tabsChanged.connect(self._update_title)
        self._watch_plate()
        errors.listen(self._on_error)

    # --- QML ---

    @pyqtProperty(str, notify=titleChanged)
    def title(self) -> str:
        return self._title

    @pyqtProperty(str, notify=focusPartChanged)
    def focusPart(self) -> str:
        """The part the Edit menu goes to: the last one that had the focus."""
        return self._focus

    @pyqtSlot(str)
    def setFocusPart(self, name: str):
        """A `PartScope` got the focus."""
        if name != self._focus:
            self._focus = name
            self.focusPartChanged.emit()

    @pyqtProperty("QVariantList", constant=True)
    def keys(self) -> List[Dict[str, Any]]:
        """The keys of the window for the popover: `[{title, note, items: [{keys, text}]}]`, from the menus."""
        sections = []
        for menu in self.app.commands.menus:
            items = [
                {"keys": ", ".join(native(key) for key in item["keys"]), "text": item["label"]}
                for item in flat(menu["entries"])
                if item["keys"]
            ]
            if menu["id"] == "page":
                items += [{"keys": keys, "text": text} for keys, text in PREVIEW_KEYS]
            if menu["id"] == "help":
                items += [{"keys": keys, "text": text} for keys, text in HELP_KEYS]
            if items:
                note = EDIT_NOTE if menu["id"] == "edit" else ""
                sections.append({"title": menu["label"], "note": note, "items": items})
        return sections

    @pyqtProperty("QVariantMap", constant=True)
    def about(self) -> Dict[str, str]:
        """*Help > About*: `name`, `version`, `description`, `license`, `homepage`, `issues`, `runtime` and `icon` (a URL)."""
        found = about({"Qt": qVersion(), "PyQt": PYQT_VERSION_STR})
        return {**asdict(found), "icon": QUrl.fromLocalFile(str(ICON)).toString()}

    @pyqtSlot(QObject, QObject)
    def attach(self, window: QObject, theme: QObject):
        """QML, when the window is made: its size of the last run, the theme for the View menu, the keys."""
        assert isinstance(window, QQuickWindow) and isinstance(theme, Theme)
        self.window, self.theme = window, theme
        theme.modeChanged.connect(self.app.commands.refresh)
        application = QGuiApplication.instance()
        assert application is not None
        application.installEventFilter(self.undo_keys)
        geometry.restore_size(window)
        self.app.commands.refresh()

    @pyqtSlot(result=bool)
    def closeAllowed(self) -> bool:
        """
        QML asks when the window is closed: with unsaved changes it asks to discard them; False keeps the window. True
        ends what the window started (`shutdown`).
        """
        if self._shut_down:
            return True
        dialogs = self.app.dialogs
        if dialogs.isOpen:
            # a question waits (in an event loop further up): it is answered first, and its code goes on before the
            # window closes; then it is closed again, and asks itself
            dialogs.reject()
            QTimer.singleShot(0, self.closeRequested.emit)
            return False
        if not self._discard_drafts and not self._may_discard("Discard them and quit?"):
            return False
        self.shutdown()
        return True

    def _may_discard(self, question: str) -> bool:
        """:return: whether there are no unsaved changes, or the user discards them (`question` asks for it)"""
        dirty = self.app.drafts.dirty_names(self.app.tabs.tabs) + [
            f"{Path(path).name} (text editor)" for path in self.app.code.dirty_files()
        ]
        if not dirty:
            return True
        answer = self.app.asker.ask(
            "Unsaved changes",
            "These drafts have changes that are not saved:\n\n" + "\n".join(dirty) + f"\n\n{question}",
            DISCARD_CANCEL,
        )
        return answer == DISCARD

    def open_directory(self, path: Path):
        """Edit the config directory `path` instead of this one, after asking about unsaved changes."""
        problem = config_dir_problem(path)
        if problem:
            self.app.asker.tell("Can't open the config directory", problem)
            return
        if self._may_discard(f"Discard them and open {path}?"):
            self.app.config.switch_to(path)

    def _choose_directory(self):
        chosen = self.app.asker.choose_directory("Open config directory", str(Path(self.app.configDir).resolve().parent))
        if chosen is not None:
            self.open_directory(Path(chosen))

    # --- Python ---

    def reveal(self, path: Path, line: int):
        """Shows a line (from 1) of a file of the config directory in the Code view, which opens."""
        self.app.toolWindows.open(CODE)
        self.app.code.reveal(Path(path), line)

    @pyqtSlot(str, int, name="reveal")
    def _reveal_from_qml(self, path: str, line: int):
        self.reveal(Path(path), line)

    def quit_discarding_drafts(self):
        """Close without asking about unsaved drafts, e.g. on SIGTERM: the drafts are lost."""
        dirty = self.app.drafts.dirty_names(self.app.tabs.tabs)
        if dirty:
            log.warning(f"Quitting, discarding the unsaved changes of: {', '.join(dirty)}")
        self._discard_drafts = True
        if self.app.dialogs.isOpen:
            self.app.dialogs.reject()
        self.closeRequested.emit()

    def shutdown(self):
        """The window closes: the parts end, the size is remembered, nothing listens anymore. Once."""
        if self._shut_down:
            return
        self._shut_down = True
        for part in self.parts.values():
            part.shutdown()
        self._follow.stop()
        self._follow_mode.stop()
        self.app.tabs.activeChanged.disconnect(self._on_editor_changed)
        self.app.tabs.tabsChanged.disconnect(self._update_title)
        self._unwatch_plate()
        errors.unlisten(self._on_error)
        if self.window is not None:
            geometry.save_size(self.window)
        application = QGuiApplication.instance()
        if application is not None:
            application.removeEventFilter(self.undo_keys)

    @property
    def editor(self) -> EditorState:
        return self.app.tabs.editor

    # --- the commands ---

    def _register_commands(self):
        app = self.app
        add = app.commands.add
        editor = lambda: self.editor  # noqa: E731
        has_session = lambda: editor().session is not None  # noqa: E731

        add(RELOAD, app.config.reload)
        add(OPEN_DIR, self._choose_directory)
        for index, path in enumerate(app.deps.recent_dirs):
            add(f"{RECENT_PREFIX}{index}", lambda path=path: self.open_directory(Path(path)))
        add(QUIT, self.closeRequested.emit)

        for id in EDIT_IDS:
            add(id, lambda id=id: self._edit(id), enabled=lambda id=id: self._can_edit(id))
        add(
            EDIT_MODE,
            lambda: editor().set_edit_mode(not editor().edit_mode),
            enabled=has_session,
            checked=lambda: editor().edit_mode,
        )
        add(SNAP, lambda: editor().set_snap(not editor().snap), enabled=has_session, checked=lambda: editor().snap)
        add(RESET_INTERACTIONS, lambda: app.preview.edit("reset_interactions"), enabled=has_session)

        add(PAGE_PREVIOUS, lambda: editor().step_page(-1), enabled=has_session)
        add(PAGE_NEXT, lambda: editor().step_page(1), enabled=has_session)
        plate = lambda: editor().plate  # noqa: E731
        add(PLATE_CLEAR, lambda: plate().clearPage(), enabled=lambda: plate().canClear)
        add(
            PLATE_LIVE,
            lambda: plate().setLive(not plate().live),
            enabled=lambda: plate().canLive,
            checked=lambda: plate().live,
        )
        add(PLATE_RESTORE, lambda: plate().restorePlate(), enabled=lambda: plate().canRestore)

        add(ZOOM_IN, lambda: app.preview.edit("zoom_in"), enabled=has_session)
        add(ZOOM_OUT, lambda: app.preview.edit("zoom_out"), enabled=has_session)
        add(ZOOM_FIT, lambda: app.preview.edit("zoom_fit"), enabled=has_session, checked=lambda: app.preview.fits)
        for id, mode in ((THEME_DARK, ThemeMode.DARK), (THEME_LIGHT, ThemeMode.LIGHT)):
            add(
                id,
                lambda mode=mode: self.theme.setMode(str(mode)),
                enabled=lambda: self.theme is not None,
                checked=lambda mode=mode: self.theme is not None and self.theme.mode == str(mode),
            )
        add(UI_ZOOM_IN, lambda: self._zoom_ui(1), enabled=lambda: self.theme is not None)
        add(UI_ZOOM_OUT, lambda: self._zoom_ui(-1), enabled=lambda: self.theme is not None)
        add(UI_ZOOM_RESET, lambda: self._zoom_ui(0), enabled=lambda: self.theme is not None)
        add(KEYS, self.keysRequested.emit)
        add(ABOUT, self.aboutRequested.emit)

    def _zoom_ui(self, steps: int):
        """The scale of the window `steps` steps larger or smaller, 0: back to 100 %. The status bar says the new scale."""
        if steps:
            self.theme.zoomBy(steps)
        else:
            self.theme.resetScale()
        self.app.status.succeeded.emit(f"UI zoom {self.theme.scalePercent} %")

    def _focused_part(self) -> Optional[PartBackend]:
        return self.parts.get(self._focus)

    def _can_edit(self, id: str) -> bool:
        action = EDIT_IDS[id]
        part = self._focused_part()
        if part is not None and action in part.editable:
            return True
        if action in ("undo", "redo"):
            step = self.editor.undoAction if action == "undo" else self.editor.redoAction
            return step["enabled"]
        return False

    def _edit(self, id: str):
        action = EDIT_IDS[id]
        part = self._focused_part()
        if part is not None and action in part.editable:
            part.edit(action)
        elif action == "undo":
            self.editor.undo()
        elif action == "redo":
            self.editor.redo()

    # --- following the active editor ---

    def _on_editor_changed(self, *_):
        self._watch_plate()
        self.app.commands.refresh()
        self._update_title()

    def _watch_plate(self):
        """The Plate menu follows the `PlateLink` of the active editor."""
        plate = self.editor.plate
        if plate is self._plate:
            return
        self._unwatch_plate()
        self._plate = plate
        plate.liveChanged.connect(self._on_plate_changed)
        plate.actionsChanged.connect(self._on_plate_changed)

    def _unwatch_plate(self):
        from PyQt6 import sip

        plate, self._plate = self._plate, None
        if plate is not None and not sip.isdeleted(plate):
            plate.liveChanged.disconnect(self._on_plate_changed)
            plate.actionsChanged.disconnect(self._on_plate_changed)

    def _on_plate_changed(self, *_):
        self.app.commands.refresh()

    def _sync_properties(self, *_):
        """The properties can only be changed in Edit mode: their view opens with it and closes without it."""
        tools = self.app.toolWindows
        wanted = self.editor.edit_mode
        if tools.isOpen(PROPERTIES) != wanted:
            tools.setOpen(PROPERTIES, wanted)

    def _update_title(self, *_):
        tab = self.app.tabs.active
        title = TITLE if tab is None else f"{'• ' if tab.dirty else ''}{tab.title} – {TITLE}"
        if title != self._title:
            self._title = title
            self.titleChanged.emit()

    def _on_error(self, text: str):
        self.app.status.failed.emit("Unexpected error (see the log)", text)

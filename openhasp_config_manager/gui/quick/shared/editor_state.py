"""
The state of the editor of a tab, without a widget: the draft it shows, the page, the selection, the mode, part mode, the
problems of the page, and what follows from a change of the draft. The preview, the properties and the code part of the
window read and drive it (`app.tabs.editor` is the one of the active tab).

Not here: zoom, fit, scrolling and the `RuntimeState` of Interact mode (the preview keeps them per tab), overlays.

For QML every property is a complete value (see `docs/development/qt-quick-phase-1b.md`, `EditorState`); Python code reads the plain
attributes (`session`, `current_index`, `selected`, ...).
"""

import logging
from collections import Counter, OrderedDict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Union

from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QKeySequence

from openhasp_config_manager.gui.domain.draft.config_draft import UndoRefusedError
from openhasp_config_manager.gui.domain.draft.model import ChangeKind, DraftChange, PartInstance
from openhasp_config_manager.gui.domain.draft.page_objects import (
    MAX_PAGE,
    count_objects,
    get_navigable_page_indices,
    get_page_objects,
    is_id_used,
    navigate,
    page_label,
    selectable_pages,
    step_page,
)
from openhasp_config_manager.gui.domain.draft.pages_data import OpenHaspDevicePagesData
from openhasp_config_manager.gui.domain.draft.part_focus import PartFocus
from openhasp_config_manager.gui.domain.draft.session import PlateSession
from openhasp_config_manager.gui.domain.file_tree import default_target_component, relative_config_path
from openhasp_config_manager.gui.domain.problems import Problem, device_font_files, find_problems
from openhasp_config_manager.gui.domain.touch_actions import page_command
from openhasp_config_manager.gui.domain.ui_session import DeviceSession
from openhasp_config_manager.gui.qtcore.operations import BusyState, OperationStatus
from openhasp_config_manager.gui.qtcore.ui_session_store import UiSessionStore
from openhasp_config_manager.gui.quick.shared.object_actions import ObjectActions
from openhasp_config_manager.gui.quick.shared.plate_link import PlateLink
from openhasp_config_manager.gui.quick.window.dialogs import Asker

LOGGER = logging.getLogger(__name__)

RELOAD, REFRESH = "reload", "refresh"
"""What `objectsChanged` says: objects were added or removed (build the page again), or only values changed."""


def _shortcut(key: QKeySequence.StandardKey) -> str:
    bindings = QKeySequence.keyBindings(key)
    return bindings[0].toString(QKeySequence.SequenceFormat.NativeText) if bindings else ""


class EditorState(QObject):
    """The state and logic of the editor of a tab (see the module)."""

    # the page changed, or what is on it (also `hasSession`, `pageCount`, `pageChoices`, `emptyHint`)
    pageChanged = pyqtSignal()
    dirtyChanged = pyqtSignal()
    selectionChanged = pyqtSignal()
    # Edit or Interact mode
    modeChanged = pyqtSignal()
    snapChanged = pyqtSignal()
    busyChanged = pyqtSignal()
    # RELOAD: objects were added or removed, the page is built again (the selection is set afterwards); REFRESH: only values
    objectsChanged = pyqtSignal(str, arguments=["how"])
    problemsChanged = pyqtSignal()
    # the pages of the files of the draft, the page or the target file changed (see `file_state`)
    fileStateChanged = pyqtSignal()
    # what is dimmed, shown (part mode) or movable changed: `is_dimmed`, `is_shown`, `is_movable`, `jsonl_dimmed_component`
    dimmingChanged = pyqtSignal()
    partChanged = pyqtSignal()
    undoChanged = pyqtSignal()
    errorChanged = pyqtSignal()
    # the key of the component of the selected object, None if not exactly one object is selected
    selectedComponentChanged = pyqtSignal(object)
    # something the GUI state file reports changed (selection, mode, problems, ...)
    stateChanged = pyqtSignal()
    # (uid of an object, text): say something next to an object, e.g. why it can't be moved
    messageRequested = pyqtSignal(int, str, arguments=["uid", "text"])
    # zoom to fit what is shown (the objects of the instance in part mode, or the plate)
    fitRequested = pyqtSignal()
    # (the path of a part, the instance or None for the first one): "Edit the part", `Tabs` opens a part tab
    editPartRequested = pyqtSignal(object, object)
    # "Done" in the bar of a part tab: `Tabs` closes the tab
    partDoneRequested = pyqtSignal()
    plateChanged = pyqtSignal()

    def __init__(
        self,
        status: OperationStatus,
        dialogs: Asker,
        ui_session: Optional[UiSessionStore] = None,
        parent: Optional[QObject] = None,
    ):
        """:param ui_session: where the choices of the user are remembered for the next start (in memory if None)"""
        super().__init__(parent)
        self.status = status
        self.dialogs = dialogs
        self._ui_session = ui_session or UiSessionStore.in_memory()
        self.busy = BusyState(self)
        self.busy.changed.connect(self._on_busy_changed)

        self.session: Optional[PlateSession] = None
        # part mode (in a part tab): the instance of a part whose objects are edited, None outside of part mode. It belongs to
        # the tab (see `set_data`)
        self.part_focus: Optional[PartFocus] = None
        # in part mode: the page around the instance is shown (dimmed), not only the objects of the instance
        self.show_page = False
        self.pages_data: Optional[OpenHaspDevicePagesData] = None
        self.current_index = 1
        # while `set_page` builds a page: the signals about the selection and the dimming, sent after `objectsChanged`
        # (see `_say`)
        self._held: Optional[List[Tuple[Any, Tuple[Any, ...]]]] = None
        self.page_objects: List[Dict] = []
        # the selected objects (draft dicts, by identity), in the order of the page
        self.selected: List[Dict] = []
        self.edit_mode = False
        self.snap = True
        # what is wrong with the objects on the page
        self.problems: List[Problem] = []
        # the component whose objects are highlighted (the others are dimmed)
        self.highlighted_component: Optional[str] = None
        # the component of the selected object, None unless exactly one is selected: the JSONL dims the other files
        self.selected_component: Optional[str] = None
        # the component the JSONL shows undimmed (the others are dimmed), None if it dims nothing
        self.jsonl_dimmed_component: Optional[str] = None
        # the error shown above the preview (e.g. sending to the plate failed), and what retries it
        self._error: Tuple[str, Optional[Callable[[], None]]] = ("", None)

        self.objects = ObjectActions(self)
        # Live preview, Clear page and Restore plate: of the editor alone, until it shares the one of its device
        self._own_plate = PlateLink(status, dialogs, view=self, parent=self)
        self._plate = self._own_plate
        self._plate.liveChanged.connect(self._on_live_changed)

    # --- Python ---

    @property
    def working_objects(self) -> OrderedDict[str, List[Dict]]:
        return self.session.working_objects

    @property
    def device(self):
        """The device of the draft, None without one."""
        return None if self.pages_data is None else self.pages_data.device

    @property
    def part_mode(self) -> Optional[PartInstance]:
        """The instance of a part whose objects are edited (see `edit_part`), None outside of part mode."""
        return None if self.part_focus is None else self.part_focus.instance

    @property
    def editing(self) -> Union[PlateSession, PartFocus]:
        """What changes the objects, depending on the mode: the part mode, or the draft outside of it."""
        return self.session if self.part_focus is None else self.part_focus

    @property
    def _undoing(self) -> Union[PlateSession, PartFocus]:
        """What undoes and redoes: the files of the part tab in part mode (see `PartFocus.undo_scope`), else the draft."""
        return self.session if self.part_mode is None else self.part_focus

    @property
    def is_dirty(self) -> bool:
        """Whether the files the editor shows have unsaved changes: in part mode those of `PartFocus.undo_scope`."""
        return self.session is not None and self._undoing.is_dirty

    @property
    def pages(self) -> List[int]:
        """The pages of the draft with objects (not page 0)."""
        return [] if self.session is None else get_navigable_page_indices(self.working_objects)

    # --- QML ---

    @pyqtProperty(bool, notify=pageChanged)
    def hasSession(self) -> bool:
        return self.session is not None

    @pyqtProperty(int, notify=pageChanged)
    def page(self) -> int:
        return self.current_index

    @pyqtProperty(int, notify=pageChanged)
    def pageCount(self) -> int:
        return len(self.pages)

    @pyqtProperty(str, notify=pageChanged)
    def pageLabel(self) -> str:
        return page_label(self.current_index)

    @pyqtProperty("QVariantList", notify=pageChanged)
    def pageChoices(self) -> List[Dict[str, Any]]:
        """The pages one can go to, with the number of objects on each."""
        if self.session is None:
            return []
        counts = Counter(
            obj["page"] for objects in self.working_objects.values() for obj in objects if isinstance(obj.get("page"), int)
        )
        return [
            {"page": page, "label": page_label(page), "count": counts.get(page, 0)}
            for page in selectable_pages(self.current_index)
        ]

    @pyqtProperty(bool, notify=modeChanged)
    def editMode(self) -> bool:
        return self.edit_mode

    @pyqtProperty(bool, notify=snapChanged)
    def snapping(self) -> bool:
        """Snap to the grid and to other objects while dragging (`snap` is the Python attribute)."""
        return self.snap

    @pyqtProperty(bool, notify=dirtyChanged)
    def dirty(self) -> bool:
        return self.is_dirty

    @pyqtProperty(bool, notify=busyChanged)
    def isBusy(self) -> bool:
        """Something is sent to the plate for this editor (`busy` is the `BusyState`)."""
        return self.busy.busy

    @pyqtProperty("QVariantList", notify=selectionChanged)
    def selection(self) -> List[int]:
        """The uids of the selected objects (`PlateSession.object_uid`), valid until the draft is loaded again."""
        return [self.session.object_uid(obj) for obj in self.selected]

    @pyqtProperty("QVariantMap", notify=undoChanged)
    def undoAction(self) -> Dict[str, Any]:
        return self._step_action("Undo")

    @pyqtProperty("QVariantMap", notify=undoChanged)
    def redoAction(self) -> Dict[str, Any]:
        return self._step_action("Redo")

    @pyqtProperty("QVariantMap", notify=partChanged)
    def partBar(self) -> Dict[str, Any]:
        """The bar of a part tab: the part, its instances, the one shown, what is worth knowing about it."""
        return self._part_bar()

    @pyqtProperty("QVariantMap", notify=errorChanged)
    def error(self) -> Dict[str, Any]:
        text, retry = self._error
        return {"text": text, "canRetry": retry is not None}

    @pyqtProperty("QVariantMap", notify=pageChanged)
    def emptyHint(self) -> Dict[str, Any]:
        """Why the page shows nothing, and whether to offer to add an object; text "" if it shows something."""
        text, add = self._empty_hint()
        return {"text": text, "addButton": add}

    @pyqtProperty(QObject, notify=plateChanged)
    def plate(self) -> PlateLink:
        """What the editor does on the plate of its device: its own, or the one of the device it shares (see `set_plate`)."""
        return self._plate

    @pyqtSlot(int)
    def goToPage(self, index: int):
        if self.session is not None:
            self.go_to_page(index)

    @pyqtSlot(int)
    def stepPage(self, step: int):
        if self.session is not None:
            self.step_page(step)

    @pyqtSlot(bool)
    def setEditMode(self, enabled: bool):
        self.set_edit_mode(enabled)

    @pyqtSlot(bool)
    def setSnap(self, enabled: bool):
        self.set_snap(enabled)

    @pyqtSlot("QVariantList")
    def selectUids(self, uids: List[int]):
        wanted = set(uids)
        self.select([obj for obj in self.page_objects if self.session.object_uid(obj) in wanted])

    @pyqtSlot(int)
    def chooseInstance(self, index: int):
        self.choose_instance(index)

    @pyqtSlot(bool)
    def setShowPage(self, show: bool):
        self.set_show_page(show)

    @pyqtSlot()
    def partDone(self):
        self.partDoneRequested.emit()

    @pyqtSlot()
    def retryError(self):
        _text, retry = self._error
        self.clear_error()
        if retry is not None:
            retry()

    @pyqtSlot()
    def dismissError(self):
        self.clear_error()

    @pyqtSlot()
    def undo(self):
        if self.session is not None:
            try:
                self._undoing.undo()
            except UndoRefusedError as ex:
                self.status.failed.emit("Undo", str(ex))

    @pyqtSlot()
    def redo(self):
        if self.session is not None:
            try:
                self._undoing.redo()
            except UndoRefusedError as ex:
                self.status.failed.emit("Redo", str(ex))

    # --- the plate ---

    def set_plate(self, plate: Optional[PlateLink]):
        """
        Share the plate actions of the device with its other tabs (see `PlateLink`), or None to use those of the editor
        alone again (its tab was closed).
        """
        plate = plate or self._own_plate
        if plate is self._plate:
            return
        self._plate.liveChanged.disconnect(self._on_live_changed)
        self._plate = plate
        plate.liveChanged.connect(self._on_live_changed)
        plate.update_actions()
        self.plateChanged.emit()

    def _on_live_changed(self, _live: bool):
        self.stateChanged.emit()

    def _on_busy_changed(self, _busy: bool):
        self.plate.update_actions()
        self.busyChanged.emit()

    def resync_page(self, index: int):
        """Bring the plate back to what it should show: the page of the draft with Live preview, its files without."""
        if self.session is None:
            return
        if self.plate.live:
            self.go_to_page(index)
        else:
            self.plate.restore_plate()

    # --- errors and messages ---

    def set_error(self, text: str, retry: Optional[Callable[[], None]] = None):
        """Show an error above the preview (e.g. sending to the plate failed), with Retry if `retry` is given."""
        self._error = (text, retry)
        self.errorChanged.emit()

    def clear_error(self):
        if self._error != ("", None):
            self._error = ("", None)
            self.errorChanged.emit()

    def show_message(self, obj: Dict, text: str):
        """Say something next to an object (the preview shows it)."""
        self.messageRequested.emit(self.session.object_uid(obj), text)

    # --- data ---

    def clear(self):
        # like a selection of nothing: the file tree no longer shows the file of a selected object
        self._set_selection([])
        self.highlighted_component = None
        self.jsonl_dimmed_component = None
        if self.session is not None:
            self.session.remove_listener(self._on_draft_changed)
        self.part_focus = None
        self.session = None
        self.plate.view_changed(self)
        self.pages_data = None
        self.current_index = 1
        self.page_objects = []
        self.problems = []
        self._error = ("", None)
        self.pageChanged.emit()
        self.objectsChanged.emit(RELOAD)
        self.selectionChanged.emit()
        self.problemsChanged.emit()
        self.errorChanged.emit()
        self.partChanged.emit()
        self.dimmingChanged.emit()
        self.dirtyChanged.emit()
        self.undoChanged.emit()
        self.stateChanged.emit()

    def set_data(
        self,
        session: PlateSession,
        pages_data: OpenHaspDevicePagesData,
        page: Optional[int] = None,
        focus: Optional[PartFocus] = None,
    ):
        """
        :param session: the draft, loaded
        :param page: the page to show, defaults to the first one (also if the draft has no such page anymore); in part mode
            the page of the instance
        :param focus: part mode (of a part tab, which owns it): edit the objects of this instance of a part of the draft
        """
        if self.session is not None and self.session is not session:
            self.session.remove_listener(self._on_draft_changed)
        new_focus = focus is not self.part_focus
        self.part_focus = focus
        self.session = session
        session.add_listener(self._on_draft_changed)
        # Live preview follows the draft itself, also while the editor is in the background
        self.plate.view_changed(self)
        self.pages_data = pages_data
        self.clear_error()
        # no highlighted file anymore, said once the page is built: until then `page_objects` are those of the draft before,
        # which a listener can't ask the new draft about (`is_dimmed` in part mode)
        self.highlighted_component = None

        pages = get_navigable_page_indices(self.working_objects)
        if self.part_mode is not None and (new_focus or page is None):
            page = self.session.page_of_instance(self.part_mode)
        if page is None or (pages and page not in pages):
            page = pages[0] if pages else 1
        self.set_page(page)
        self._update_jsonl_dimming()
        # e.g. the draft was loaded again: it goes on in part mode if the instance is still included (also says the dimming)
        self._update_part_mode(fit=new_focus)
        self.dirtyChanged.emit()
        self.undoChanged.emit()
        # e.g. the draft was reverted: show the reloaded objects
        self.plate.draft_changed()

    def set_page(self, index: int):
        """Show a page (not on the plate: see `go_to_page`)."""
        LOGGER.debug(f"Setting page index {index}")
        self.current_index = index
        self.page_objects = get_page_objects(self.working_objects, index=index)
        # the problems first, then the selection, then the signals: whatever a listener reads (`stateChanged`) must neither
        # name removed objects (problems) nor objects of the draft before it was loaded again (selection). What is said
        # about the selection and the dimming comes after `objectsChanged`: a listener that shows the objects (the preview)
        # asks about the objects it has, which are those of the new page only once it was told so.
        self._held = []
        try:
            self._find_problems()
            self._set_selection([])
        finally:
            held, self._held = self._held, None
        self.problemsChanged.emit()
        self.objectsChanged.emit(RELOAD)
        for signal, args in held:
            signal.emit(*args)
        self.stateChanged.emit()
        self.pageChanged.emit()
        self.fileStateChanged.emit()
        self.plate.update_actions()

    def _on_draft_changed(self, change: DraftChange):
        """Show a change of the draft: every edit, undo and redo ends here, wherever it was made."""
        if change.kind in (ChangeKind.UNDO, ChangeKind.REDO):
            self._show_undone(change)
        elif change.kind == ChangeKind.SAVE:
            pass
        elif change.adds_or_removes:
            self._reload_page(select=change.added if change.selected is None else change.selected)
        else:
            # objects with templates that refer to the changed ones may have changed too
            self._update_page_views()
            self.objectsChanged.emit(REFRESH)
            # e.g. a position that is a template now can't be dragged anymore
            self.dimmingChanged.emit()
        if self.part_mode is not None:
            # the instances of the part can change
            self.partChanged.emit()
        self.dirtyChanged.emit()
        self.fileStateChanged.emit()
        self.undoChanged.emit()

    def _reload_page(self, select: List[Dict] = ()):
        """Builds the page again from the draft after objects were added or removed, and selects the given objects."""
        self.set_page(self.current_index)
        self.select(list(select))

    # --- page navigation ---

    def go_to_page(self, index: int):
        """Show a page, also on the plate with Live preview."""
        self.set_page(index)
        self.plate.show_page(index, self)

    def step_page(self, step: int):
        # the pages of the dropdown, in its order
        new_index = step_page(selectable_pages(self.current_index), self.current_index, step)
        if new_index is not None:
            self.go_to_page(new_index)

    def go_to_home_page(self):
        pages = self.pages
        if pages:
            self.go_to_page(pages[0])

    def run_page_command(self, command: str):
        """A touch on an object ran a command of its `action` (Interact mode): the page changes here."""
        LOGGER.debug(f"Command of an object in the preview: {command}")
        destination = page_command(command)
        if destination in ("next", "prev", "back"):
            # like on the plate: the settings of the page limit where the buttons lead (the toolbar can go to any page)
            start_page = self.pages_data.device.config.hasp.startpage
            destination = navigate(self.working_objects, self.current_index, destination, start_page)
        if isinstance(destination, int) and 1 <= destination <= MAX_PAGE:
            self.go_to_page(destination)

    # --- undo ---

    def _step_action(self, title: str) -> Dict[str, Any]:
        """
        What Undo or Redo would do in the files of the device, in part mode in those of the part tab (edits through other
        tabs and devices change them too).
        """
        session = self.session
        undoing = None if session is None else self._undoing
        step = None if undoing is None else (undoing.next_undo if title == "Undo" else undoing.next_redo)
        text = title if step is None else f"{title} {step.description}"
        key = _shortcut(QKeySequence.StandardKey.Undo if title == "Undo" else QKeySequence.StandardKey.Redo)
        tip = f"{text} ({key})" if key else text
        if step is not None and len(step.files) > 1:
            tip += f"\nChanges {', '.join(session.display_paths(step.files))}"
        if step is not None and step.changed_since:
            tip += f"\nRefused: {', '.join(session.display_paths(step.changed_since))} changed since"
        return {"enabled": step is not None, "text": text, "tip": tip}

    def update_undo_actions(self):
        """Edits through other tabs can change what Undo and Redo do here (e.g. this tab became the active one)."""
        self.undoChanged.emit()

    def _show_undone(self, change: DraftChange):
        """Show what an undo or redo changed: on its page, with the changed objects selected."""
        pages = get_navigable_page_indices(self.working_objects)
        # the objects of page 0 are on every page
        shown = {self.current_index, 0}
        candidates = sorted(page for page in change.pages if isinstance(page, int) and page in pages)
        if not change.pages & shown and candidates:
            self.go_to_page(candidates[0])
            shown = {self.current_index, 0}
        self._reload_page(select=[obj for obj in change.objects if obj.get("page") in shown])
        done = "Undone" if change.kind == ChangeKind.UNDO else "Redone"
        self.status.succeeded.emit(f"{done}: {change.description}")

    # --- mode and selection ---

    def set_edit_mode(self, enabled: bool):
        """Edit (select, move, change objects) or Interact (touch them like on the plate)."""
        if enabled == self.edit_mode:
            return
        self.edit_mode = enabled
        if not enabled:
            self._set_selection([])
        self.modeChanged.emit()
        self.dimmingChanged.emit()
        self.stateChanged.emit()

    def set_snap(self, enabled: bool):
        if enabled != self.snap:
            self.snap = enabled
            self.snapChanged.emit()

    def select(self, objects: List[Dict]):
        """
        Select objects of the page (by identity), in Edit mode only, and only those that can be (in part mode those of the
        instance); the others are left out.
        """
        if not self.edit_mode or self.session is None:
            objects = []
        wanted = [obj for obj in self.page_objects if any(obj is other for other in objects) and self.is_selectable(obj)]
        self._set_selection(wanted)

    def _set_selection(self, objects: List[Dict]):
        if len(objects) == len(self.selected) and all(a is b for a, b in zip(objects, self.selected)):
            return
        self.selected = objects
        if self.session is not None:
            # e.g. typing into the same property of another object is another step
            self.session.end_merging()
        self._say(self.selectionChanged)
        self._say(self.stateChanged)
        # the file of a single selected object is selected in the file tree (see `selectedComponentChanged`)
        key = self.session.component_of(objects[0]).key if len(objects) == 1 else None
        self.selected_component = key
        if self.highlighted_component not in (None, key) and key is not None:
            # the object of another file was selected: the highlight would not match the file tree anymore
            self.highlight_component(None)
        else:
            self._update_jsonl_dimming()
        self._say(self.selectedComponentChanged, key)

    def _say(self, signal, *args):
        """Emit a signal about the selection or the dimming, or hold it back while `set_page` builds the page (once)."""
        if self._held is None:
            signal.emit(*args)
        elif not any(held is signal and held_args == args for held, held_args in self._held):
            self._held.append((signal, args))

    def is_movable(self, obj: Dict) -> bool:
        """Whether an object can be dragged in Edit mode (see `ObjectActions.is_movable`)."""
        return self.session is None or self.objects.is_movable(obj)

    def is_selectable(self, obj: Dict) -> bool:
        """In part mode only the objects of the part."""
        return self.session is None or self.editing.is_selectable(obj)

    def is_dimmed(self, obj: Dict) -> bool:
        """Whether the preview dims an object: outside of the highlighted file, or around the instance in part mode."""
        if self.session is not None and self.part_mode is not None:
            # the objects around the instance of the part (while the page is shown)
            return not self.part_focus.is_selectable(obj)
        return self._outside_of(self.highlighted_component, obj)

    def is_shown(self, obj: Dict) -> bool:
        """In part mode without the page: only the objects of the instance."""
        if self.session is None or self.part_mode is None or self.show_page:
            return True
        return self.part_focus.is_selectable(obj)

    def is_jsonl_dimmed(self, obj: Dict) -> bool:
        """Whether the Page JSONL dims the line of an object (see `jsonl_dimmed_component`)."""
        return self._outside_of(self.jsonl_dimmed_component, obj)

    def _update_page_views(self):
        """Update what is derived from the objects of the page: the problems."""
        self._find_problems()
        self.problemsChanged.emit()
        self.stateChanged.emit()

    def _find_problems(self):
        device = self.pages_data.device
        screen = device.config.openhasp_config_manager.device.screen
        self.problems = find_problems(
            self.page_objects, screen.width, screen.height, font_files=device_font_files(device),
            font_charset=device.config.openhasp_config_manager.device.font_charset,
        )

    def validate_property(self, obj: Dict, key: str, value: Any) -> Optional[str]:
        if key == "id" and is_id_used(self.working_objects, obj.get("page"), value, ignore=obj):
            return f"Id {value} is already used on page {obj.get('page')}."
        return None

    def _empty_hint(self) -> Tuple[str, bool]:
        if self.session is None:
            return "", False
        if not self.working_objects:
            return f"This device has no .jsonl files.\nAdd one to {self.pages_data.device.path} to create pages.", False
        if count_objects(self.working_objects) == 0:
            return "This device has no objects yet.", True
        if not any(obj.get("page") == self.current_index for obj in self.page_objects):
            what = "No object is on all pages." if self.current_index == 0 else f"Page {self.current_index} is empty."
            return what, True
        return "", False

    # --- files ---

    @property
    def target_component(self) -> Optional[str]:
        """
        The key of the component new objects of the current page are added to: the one the user chose, or a default. In part
        mode the key of the part.
        """
        if self.session is None:
            return None
        if self.part_mode is not None:
            return self.part_focus.component
        chosen = self._device_ui_session().target_file
        for component in self.session.components:
            if relative_config_path(component.path, self.session.device.path) == chosen:
                return component.key
        return default_target_component(self.session.components, self.working_objects, self.current_index)

    def set_target_component(self, key: str):
        """Add new objects to this component (of the current device) from now on."""
        component = next(component for component in self.session.components if component.key == key)
        self._device_ui_session().target_file = relative_config_path(component.path, self.session.device.path)
        self._ui_session.save()
        self.fileStateChanged.emit()

    def _device_ui_session(self) -> DeviceSession:
        return self._ui_session.session.device(self.session.device.name)

    def file_state(self) -> Tuple[Dict[str, Set[int]], int, Optional[str]]:
        """:return: the pages each component has objects on, the current page, and the target component"""
        pages = {key: {obj.get("page") for obj in objects} for key, objects in self.working_objects.items()}
        return pages, self.current_index, self.target_component

    def highlight_component(self, key: Optional[str]):
        """Dim all objects that are not in the given component, or none (None). In part mode the objects of the part stay."""
        self.highlighted_component = key
        self._update_jsonl_dimming()
        self._say(self.dimmingChanged)

    def _update_jsonl_dimming(self):
        """
        The JSONL dims the lines of the other files: of the highlighted file, or else of the file of the selected objects. The
        preview dims nothing for a selection, the objects around the selected ones are needed to edit them.
        """
        key = self.highlighted_component or self.selected_component
        if key != self.jsonl_dimmed_component:
            self.jsonl_dimmed_component = key
            self._say(self.dimmingChanged)

    def _outside_of(self, key: Optional[str], obj: Dict) -> bool:
        """:return: whether an object is not in the component (False for all objects if None)"""
        return key is not None and self.session.component_of(obj).key != key

    # --- part mode ---

    def edit_part(self, part: Path, instance: Optional[PartInstance] = None):
        """ "Edit the part": `Tabs` opens a part tab for it, in an instance of the draft of the editor (the first by default)."""
        if self.session is not None:
            self.editPartRequested.emit(part, instance)

    def edit_part_of(self, obj: Dict):
        """ "Edit the part" of an included object, in its instance."""
        instance = self.session.instance_of(obj)
        self.edit_part(instance.part, instance)

    def choose_instance(self, index: int):
        """Another instance of the part in the bar: the part tab edits the part in it."""
        focus = self.part_focus
        instances = self.session.part_instances(focus.part)
        if not 0 <= index < len(instances):
            return
        focus.move_to(instances[index])
        self.go_to_page(self.session.page_of_instance(focus.instance))
        self._update_part_mode(fit=True)

    def set_show_page(self, show: bool):
        """In part mode: show the page around the instance (dimmed), or only the objects of the instance, zoomed to fit them."""
        self.show_page = show
        self.partChanged.emit()
        if self.part_mode is not None:
            self._update_part_mode(fit=True)

    def _update_part_mode(self, fit: bool = False):
        """
        Show whether the editor is in part mode: the bar, what is shown, dimmed and can be selected.
        :param fit: zoom to fit what is shown (the objects of the instance, or the plate)
        """
        self.partChanged.emit()
        self.dimmingChanged.emit()
        if fit:
            self.fitRequested.emit()
        self.fileStateChanged.emit()
        self.undoChanged.emit()
        self.stateChanged.emit()

    def _part_bar(self) -> Dict[str, Any]:
        mode = self.part_mode
        if mode is None or self.session is None:
            return {"shown": False, "path": "", "instances": [], "current": -1, "hint": "", "alone": False, "showPage": False}
        session = self.session
        instances = session.part_instances(mode.part)
        part = session.part_source(mode.part)
        alone = session.is_part_alone
        hints = []
        if alone:
            hints.append(
                f"No page of {session.device.name} includes it: it is shown on its own, with the vars of the Instance "
                "group in the Properties (they are not saved)."
            )
        if part.is_common:
            includers = self.pages_data.part_includers.get(part.path.resolve(), [])
            devices = sorted({device for device, _path in includers})
            if includers:
                shown = "" if alone else f" Only the instances of {session.device.name} are shown."
                hints.append(
                    f"A shared part: saving it changes every device that includes it ({len(includers)} "
                    f"file{'' if len(includers) == 1 else 's'} of {len(devices)} device{'' if len(devices) == 1 else 's'}: "
                    f"{', '.join(devices)}).{shown}"
                )
        return {
            "shown": True,
            "path": relative_config_path(part.path, session.device.path),
            "instances": [session.describe_instance(instance) for instance in instances],
            "current": instances.index(mode) if mode in instances else -1,
            "hint": "\n\n".join(hints),
            "alone": alone,
            "showPage": self.show_page,
        }

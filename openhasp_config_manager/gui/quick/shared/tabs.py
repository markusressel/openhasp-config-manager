"""
The tabs above the preview (`app.tabs`): one per open device (its pages) and the part tabs, each with its own
`EditorState`. It replaces `DeviceTabs` and the tab, part tab and restore code of `MainWindow` (both stay for the widget
window until Phase 4). Loading a device and what a change on disk does to the drafts of the tabs is in `tab_loading.py`.

There is always an editor (`editor`): the one of the active tab, or a spare one without a draft, so QML never binds to
null. An editor of a closed tab is deleted only after `activeChanged` told everybody about the next one.

Everything that asks (`Dialogs.ask` waits in a nested event loop) checks afterwards that its tab is still open.
"""

import logging
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot

from openhasp_config_manager.gui.domain.draft.files import LoadedDevice
from openhasp_config_manager.gui.domain.draft.model import PartInstance
from openhasp_config_manager.gui.domain.draft.pages_data import OpenHaspDevicePagesData
from openhasp_config_manager.gui.domain.draft.part_focus import PartFocus
from openhasp_config_manager.gui.domain.draft.session import PlateSession
from openhasp_config_manager.gui.domain.gui_state import relative
from openhasp_config_manager.gui.domain.ui_session import TabSession
from openhasp_config_manager.gui.qtcore.operations import OperationStatus
from openhasp_config_manager.gui.qtcore.ui_session_store import UiSessionStore
from openhasp_config_manager.gui.quick.models import KeyedListModel
from openhasp_config_manager.gui.quick.shared.config import EMPTY, ERROR, LOADING, ConfigDirectory
from openhasp_config_manager.gui.quick.shared.drafts import Drafts, SessionKey
from openhasp_config_manager.gui.quick.shared.editor_state import EditorState
from openhasp_config_manager.gui.quick.shared.plates import Plates, tone_of
from openhasp_config_manager.gui.quick.shared.tab_loading import DiskChanges, TabLoading
from openhasp_config_manager.gui.quick.window.dialogs import DISCARD, SAVE, Asker, Button
from openhasp_config_manager.openhasp_client.model.device import Device

LOGGER = logging.getLogger(__name__)

# marks a tab with unsaved changes
DIRTY_MARK = "•"

RELOAD, RETRY = "reload", "retry"
"""The actions of `Tabs.message`."""


def _message(kind: str = "", icon: str = "", title: str = "", text: str = "", actions=()) -> Dict[str, Any]:
    """What the center shows instead of an editor: every key always there (`kind` "" for none)."""
    return {"kind": kind, "icon": icon, "title": title, "text": text, "actions": [dict(action) for action in actions]}


class Tab:
    """
    An open device: its own editor (page, mode, selection), and what was loaded of the device, so switching to the tab
    shows it again without loading anything. The tabs of a device share what was loaded of it, its draft and its plate.
    """

    is_part = False

    def __init__(self, name: str, editor: EditorState):
        self.name = name
        self.editor = editor
        # None while the device is loading, or if it couldn't be loaded
        self.device: Optional[Device] = None
        self.loaded: Optional[LoadedDevice] = None
        self.pages_data: Optional[OpenHaspDevicePagesData] = None
        # the (device name, cmd component) of the draft of the pages (see `Drafts.sessions`)
        self.session_key: Optional[SessionKey] = None
        # what the center shows instead of the editor while the device is loading or failed to load (see `_message`)
        self.message: Optional[Dict[str, Any]] = None
        # files that changed on disk while the tab was in the background: applied when it is shown again
        self.changed_files: Set[Path] = set()

    @property
    def id(self) -> str:
        """Stable while the tab is open: the key of its row in `Tabs.model`."""
        return f"dev:{self.name}"

    @property
    def title(self) -> str:
        return self.name

    @property
    def dirty(self) -> bool:
        """Whether the files the tab shows have unsaved changes (of a part tab: see `PartFocus.undo_scope`)."""
        return self.editor.is_dirty


class PartTab(Tab):
    """
    A part tab ("Edit the part", see `Tabs.edit_part`): one instance of a part of a device, its objects alone or on its
    page (dimmed). It owns its part mode (`focus`), in the draft of the pages of the device, or in a draft of the part on
    its own (`Drafts.load_part_alone`) if no page of the device includes it.
    """

    is_part = True

    def __init__(self, name: str, editor: EditorState, part: Path, focus: PartFocus, cfg_root: Path):
        super().__init__(name, editor)
        # resolved
        self.part = part
        self.focus = focus
        self._relative = relative(part, cfg_root)

    @property
    def id(self) -> str:
        return f"part:{self.name}:{self._relative}"

    @property
    def alone(self) -> bool:
        """Whether the part is shown on its own, in a draft of its own that is in no file."""
        return self.focus.session.is_part_alone

    @property
    def title(self) -> str:
        return f"{self.part.name} · {self.name}"


class Tabs(TabLoading, QObject):
    """See the module."""

    # (the active tab, the one that was active before), each None if there is none; the parts follow `editor`
    activeChanged = pyqtSignal(object, object)
    tabOpened = pyqtSignal(str)
    tabClosed = pyqtSignal(str)
    # a tab was opened, closed or moved
    tabsChanged = pyqtSignal()
    # (device name, "" for none): something the state file reports about the tabs of a device changed
    stateChanged = pyqtSignal(str)
    # (device name, Device): a device was loaded, its tabs show it
    deviceLoaded = pyqtSignal(str, object)
    messageChanged = pyqtSignal()

    def __init__(
        self,
        config: ConfigDirectory,
        drafts: Drafts,
        plates: Plates,
        status: OperationStatus,
        dialogs: Asker,
        ui_session: UiSessionStore,
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent)
        self.config = config
        self.drafts = drafts
        self.plates = plates
        self.status = status
        self.dialogs = dialogs
        self.ui_session = ui_session
        self.tabs: List[Tab] = []
        self.active: Optional[Tab] = None
        self._model = KeyedListModel(self)
        self._disk_changes = DiskChanges(self)
        # the editor without a tab, None while every editor has one
        self._spare: Optional[EditorState] = self._create_editor()
        # the spare editor while it goes to a new tab, until that tab is the active one: `editor` is never None
        self._handed_over: Optional[EditorState] = None
        # saves a draft after asking (`DraftActions.save` of the shell), for a part on its own whose tab closes
        self.save_draft: Optional[Callable[[PlateSession], bool]] = None
        # open the tabs of the last session once the devices are loaded the first time
        self._restore_selection = True
        # while the tabs of the last session are opened: the part tabs to open once their device is loaded, by device
        self._parts_to_restore: Dict[str, List[TabSession]] = {}
        # the tab of the last session that was active, if it is one of `_parts_to_restore`
        self._part_to_activate: Optional[TabSession] = None
        self._init_loading()

        config.stateChanged.connect(self._on_config_state)
        config.changedOnDisk.connect(self._on_config_changed)
        plates.connectionChanged.connect(lambda *_: self._update_model())
        plates.liveChanged.connect(lambda *_: self._update_model())

    # --- QML ---

    @pyqtProperty(QObject, constant=True)
    def model(self) -> KeyedListModel:
        """The tabs: `{title, dirty, severity, tone, live, tooltip, isPart}` by their ids."""
        return self._model

    @pyqtProperty(QObject, constant=True)
    def diskChanges(self) -> DiskChanges:
        """The banner of files that changed on disk while the draft has changes (`shown`, `text`, `reload`, `keep`)."""
        return self._disk_changes

    @pyqtProperty(str, notify=activeChanged)
    def activeId(self) -> str:
        return "" if self.active is None else self.active.id

    @pyqtProperty(QObject, notify=activeChanged)
    def editor(self) -> EditorState:
        """The editor the window shows: of the active tab, or the spare one without a tab (never None)."""
        if self.active is not None:
            return self.active.editor
        return self._spare if self._spare is not None else self._handed_over

    @pyqtProperty(bool, notify=tabsChanged)
    def hasTabs(self) -> bool:
        return bool(self.tabs)

    @pyqtProperty("QVariantMap", notify=messageChanged)
    def message(self) -> Dict[str, Any]:
        """What the center shows instead of the editor (`kind` "" for the editor): loading, an error, why it is empty."""
        tab = self.active
        if tab is not None:
            return tab.message if tab.device is None and tab.message is not None else _message()
        state = self.config.state
        if state == LOADING:
            return _message("loading", "", "Loading devices…", str(self.config.config_manager.cfg_root))
        if state == ERROR:
            return _message(
                "error",
                "alert-circle-outline",
                "Could not load the config directory",
                self.config.errorText,
                [{"id": RELOAD, "text": "Retry", "icon": "refresh"}],
            )
        if state == EMPTY:
            return _message(
                "message",
                "tablet-cellphone",
                "No devices found",
                f"openhasp-config-manager looks for devices in\n{self.config.devices_dir}\n\n"
                f"Create one folder per plate there, containing the plate's config.json "
                f'(see the README, section "Folder Structure"), then reload.',
                [{"id": RELOAD, "text": "Reload", "icon": "refresh"}],
            )
        return _message(
            "message",
            "gesture-tap",
            "Select a device",
            "Choose a plate from the list on the left to preview and edit its pages.",
        )

    @pyqtSlot(str)
    def activate(self, tab_id: str):
        tab = self._by_id(tab_id)
        if tab is not None:
            self.activate_tab(tab)

    @pyqtSlot(str)
    def close(self, tab_id: str):
        tab = self._by_id(tab_id)
        if tab is not None:
            self.close_tab(tab)

    @pyqtSlot(int, int)
    def move(self, source: int, target: int):
        """The user moved a tab to another place."""
        if 0 <= source < len(self.tabs) and 0 <= target < len(self.tabs) and source != target:
            self.tabs.insert(target, self.tabs.pop(source))
            self._update_model()
            self._on_tabs_changed()

    @pyqtSlot(str)
    def openDevice(self, name: str):
        """
        Focus the tab of the device, or open one and load the pages of the device in the background. The device of the
        active tab is loaded again (to reflect any changes on disk).
        """
        tab = self.find(name)
        if tab is not None and tab is not self.active:
            self.activate_tab(tab)
            return
        if tab is None:
            tab = self._open(name)
        self.load_device(name)

    @pyqtSlot(str)
    def messageAction(self, action: str):
        """A button of `message`."""
        if action == RELOAD:
            self.config.reload()
        elif action == RETRY and self.active is not None:
            self.load_device(self.active.name)

    # --- Python ---

    def _by_id(self, tab_id: str) -> Optional[Tab]:
        return next((tab for tab in self.tabs if tab.id == tab_id), None)

    def find(self, name: str) -> Optional[Tab]:
        """:return: the tab of the pages of a device"""
        return next((tab for tab in self.tabs if tab.name == name and not tab.is_part), None)

    def find_part(self, name: str, part: Path) -> Optional[PartTab]:
        """:return: the part tab of a part (resolved) of a device"""
        return next((tab for tab in self.tabs if tab.is_part and tab.name == name and tab.part == part), None)

    def of_device(self, name: str) -> List[Tab]:
        """:return: the tabs of a device: of its pages and of its parts"""
        return [tab for tab in self.tabs if tab.name == name]

    def tab_of(self, editor: EditorState) -> Optional[Tab]:
        return next((tab for tab in self.tabs if tab.editor is editor), None)

    @property
    def editors(self) -> List[EditorState]:
        return [tab.editor for tab in self.tabs] + ([] if self._spare is None else [self._spare])

    @property
    def session(self) -> Optional[PlateSession]:
        """
        The draft in the active tab: of the pages of the device, also in a part tab, or of a part on its own (see
        `edit_part`).
        """
        tab = self.active
        if tab is None or tab.device is None:
            return None
        if tab.is_part:
            return tab.focus.session
        return self.drafts.sessions.get(tab.session_key)

    def shown_keys(self, session: PlateSession) -> Set[str]:
        """
        :return: the keys of the files and parts that the tab of a draft shows: those of its device, or for the active part
            tab, its part and the files that include its instance (see `PartFocus.undo_scope`)
        """
        tab = self.active
        if tab is not None and tab.is_part and not tab.alone and tab.focus.session is session:
            return set(tab.focus.undo_scope)
        return set(session.file_keys) | set(session.part_keys)

    def is_part_file(self, path: Path) -> bool:
        """
        :return: whether a file can be edited as a part in the active tab: a .jsonl file that is not a page file of its
            device (shown on its own if no page includes it)
        """
        tab = self.active
        if tab is None or tab.loaded is None or path.suffix != ".jsonl" or not path.is_file():
            return False
        return path.resolve() not in {component.path.resolve() for component in tab.loaded.components}

    # --- editors ---

    def _create_editor(self) -> EditorState:
        """An editor for a tab. What it reports reaches the window only while its tab is the active one."""
        editor = EditorState(self.status, self.dialogs, ui_session=self.ui_session, parent=self)

        def active(slot):
            return lambda *args: slot(*args) if editor is self.editor else None

        editor.dirtyChanged.connect(lambda: self._update_model())
        # the state file describes every tab, and the image of each open device
        editor.stateChanged.connect(lambda: self._on_editor_state_changed(editor))
        editor.dirtyChanged.connect(lambda: self._on_editor_state_changed(editor))
        editor.pageChanged.connect(lambda: self._on_editor_state_changed(editor))
        editor.editPartRequested.connect(active(lambda part, instance: self.edit_part(part, instance, editor.session)))
        editor.partDoneRequested.connect(active(lambda: self.close_tab(self.active)))
        editor.busy.changed.connect(lambda busy: self._on_busy(editor, busy))
        return editor

    def _on_busy(self, editor: EditorState, busy: bool):
        tab = self.tab_of(editor)
        if tab is not None:
            self.plates.set_sending(tab.name, editor, busy)

    def _take_editor(self) -> EditorState:
        editor, self._spare = self._spare or self._create_editor(), None
        if self.active is None:
            self._handed_over = editor
        return editor

    # --- opening, activating, closing ---

    def _open(self, name: str) -> Tab:
        """A new tab for the pages of a device, which becomes the active one."""
        tab = Tab(name, self._take_editor())
        # a new tab starts in interaction mode, not editing its objects by accident
        tab.editor.set_edit_mode(False)
        self._add(tab, len(self.tabs))
        self.activate_tab(tab)
        return tab

    def _open_part(self, name: str, part: Path, focus: PartFocus, after: Optional[Tab] = None) -> PartTab:
        """A new part tab of a device, next to the active tab (or `after`); the caller activates it."""
        tab = PartTab(name, self._take_editor(), part, focus, self.config.cfg_root)
        after = after or self.active
        self._add(tab, len(self.tabs) if after is None else self.tabs.index(after) + 1)
        return tab

    def _add(self, tab: Tab, index: int):
        self.tabs.insert(index, tab)
        # the connection to the plate of the device and its `PlateLink`, shared by its tabs, until the last of them closes
        link = self.plates.open(tab.name, tab)
        tab.editor.set_plate(link)
        if link.view is None:
            link.set_view(tab.editor)
        self._update_model()
        self.tabOpened.emit(tab.id)
        self.tabsChanged.emit()

    def activate_tab(self, tab: Tab):
        """
        Make a tab the active one: the parts follow it, nothing is loaded again. The connection and Live preview of the
        previous one keep running.
        """
        if tab is self.active:
            return
        previous, self.active = self.active, tab
        self._handed_over = None
        self._on_activated(tab, previous)
        self.activeChanged.emit(tab, previous)

    def _on_activated(self, tab: Optional[Tab], previous: Optional[Tab]):
        if previous is not None and self.diskChanges.shown:
            # offered again when the tab is shown again
            previous.changed_files |= {self.config.cfg_root / path for path in self.diskChanges.paths}
        self.diskChanges.hide()
        # edits through other tabs can change what Undo and Redo do here
        self.editor.update_undo_actions()
        if tab is not None:
            # the plate shows the page of the tab of its device that was active last
            self.plates.link(tab.name).set_view(tab.editor)
        self._show_tab(tab)
        if tab is not None and tab.device is not None and tab.changed_files:
            changed, tab.changed_files = tab.changed_files, set()
            self.apply_changes_to_draft(changed)

    def _show_tab(self, tab: Optional[Tab]):
        """What follows the active tab here: the plate of the status, the remembered device and tabs, the message."""
        self.plates.set_active(None if tab is None else tab.name)
        self.ui_session.session.selected_device = None if tab is None else tab.name
        self.ui_session.save()
        self._remember_tabs()
        self.messageChanged.emit()
        self.stateChanged.emit("" if tab is None else tab.name)

    def close_tab(self, tab: Tab) -> bool:
        """
        Close a tab. The drafts stay (`Drafts.sessions`), except the one of a part on its own, which asks to be saved first.
        With the last tab of a device its connection and Live preview end.
        :return: whether it was closed
        """
        if tab not in self.tabs:
            # closed already, e.g. while a question about another tab waited (`close_device`)
            return True
        if tab.is_part and tab.alone and tab.focus.session.is_dirty:
            self.activate_tab(tab)
            if not self._ask_to_save_part_alone(tab):
                return False
            if tab not in self.tabs:
                # closed while the question waited
                return True
        others = [other for other in self.of_device(tab.name) if other is not tab]
        link = self.plates.link(tab.name)
        if link.view is tab.editor:
            # the plate goes on with the page of another tab of the device
            link.set_view(others[0].editor if others else None)
        if tab.is_part:
            tab.focus.close()
        tab.editor.clear()
        tab.editor.set_plate(None)
        if not others:
            self._skip_parts_to_restore(tab.name, "its tab was closed")
        # what its editor still sends doesn't count for the plate anymore (its `busy` isn't followed after the tab is gone)
        self.plates.set_sending(tab.name, tab.editor, False)
        self._remove(tab)
        self.plates.close(tab.name, tab)
        self._update_model()
        self.tabClosed.emit(tab.id)
        self.tabsChanged.emit()
        self._on_tabs_changed()
        return True

    def _remove(self, tab: Tab):
        """Remove a tab; the tab next to it becomes the active one. Its editor is deleted, or kept as the spare one."""
        index = self.tabs.index(tab)
        self.tabs.remove(tab)
        editor = tab.editor
        if not self.tabs:
            self._spare, editor = editor, None
        if tab is self.active:
            self.active = None
            following = self.tabs[min(index, len(self.tabs) - 1)] if self.tabs else None
            if following is None:
                self._on_activated(None, tab)
                self.activeChanged.emit(None, tab)
            else:
                self.activate_tab(following)
        if editor is not None:
            self._delete_editor(editor)

    @staticmethod
    def _delete_editor(editor: EditorState):
        """
        The editor of a closed tab goes, after everybody follows the next editor (QML may still bind to this one until
        then), and not while it still sends to the plate: what sends calls it back when done (`run_busy`, `set_error`).
        """
        if not editor.busy.busy:
            editor.deleteLater()
            return

        def __when_done(busy: bool):
            if not busy:
                editor.deleteLater()

        editor.busy.changed.connect(__when_done)

    def close_device(self, name: str):
        """Close the tabs of a device, until one is not closed (a question of a part on its own was cancelled)."""
        for tab in list(self.of_device(name)):
            if not self.close_tab(tab):
                break

    def _ask_to_save_part_alone(self, tab: PartTab) -> bool:
        """
        The draft of a part on its own goes away with its tab: save its changes first?
        :return: whether the tab can be closed (not if the user cancelled, or the save failed)
        """
        buttons = [Button(DISCARD, "Discard", "destroy"), Button("cancel", "Cancel", "reject")]
        if self.save_draft is not None:
            buttons.insert(0, Button(SAVE, "Save", "accept"))
        answer = self.dialogs.ask(
            "Unsaved part", f"Save the changes of {tab.part.name}? Its draft goes away with its tab.", buttons
        )
        if answer == SAVE:
            return tab not in self.tabs or self.save_draft(tab.focus.session)
        return answer == DISCARD

    # --- the model ---

    def _update_model(self):
        self._model.show([(tab.id, self._row(tab)) for tab in self.tabs])

    def _row(self, tab: Tab) -> Dict[str, Any]:
        """
        A tab: its device (and part), marked if the files it shows have unsaved changes, the connection to the plate
        (severity, or Live preview while it is on), the details in the tooltip.
        """
        status = self.plates.get(tab.name).status
        live = self.plates.is_live(tab.name)
        dirty = tab.dirty
        what = tab.name
        if tab.is_part:
            described = tab.focus.describe() if tab.focus.is_active else None
            where = "on its own" if tab.alone else f"at {described or '–'}"
            what = f"The part {tab.part.name} of {tab.name}, {where}"
        lines = [f"{what}: unsaved changes" if dirty else what, "", status.summary[0], status.details]
        if live:
            lines.append("Live preview is on: the draft is sent to the plate while you edit it, also from other tabs.")
        return {
            "title": tab.title,
            "dirty": dirty,
            "severity": str(status.summary[1]),
            "tone": tone_of(status.summary[1]),
            "live": live,
            "tooltip": "\n".join(lines),
            "isPart": tab.is_part,
        }

    def title(self, tab: Tab) -> str:
        """The title as the tab bar shows it (with the mark of unsaved changes)."""
        return f"{tab.title} {DIRTY_MARK}" if tab.dirty else tab.title

    # --- part tabs ---

    def edit_part(self, part: Path, instance: Optional[PartInstance] = None, session: Optional[PlateSession] = None):
        """
        "Edit the part": open a part tab for a part of the device of the active tab, or focus the one that is open. It shows
        the part in an instance of the pages of the device (the first one by default), or on its own if no page includes it
        (see `Drafts.load_part_alone`).

        :param instance: the instance to edit, of the draft `session` (one in another draft is not used)
        """
        tab = self.active
        if tab is None or tab.device is None:
            return
        name = tab.name
        pages = self.drafts.sessions[tab.session_key]
        part = part.resolve()
        if pages.component_at(part) is not None:
            self.status.failed.emit(
                f"Editing the part {part.name}", "it is a page file of the device: edit its objects on the page"
            )
            return
        instances = pages.part_instances(part)
        if session is not pages or instance not in instances:
            instance = None
        existing = self.find_part(name, part)
        if existing is not None:
            if instance is not None and not existing.alone and existing.focus.instance != instance:
                existing.focus.move_to(instance)
                existing.editor.set_data(session=pages, pages_data=existing.pages_data, focus=existing.focus)
            self.activate_tab(existing)
            return
        try:
            if instances:
                focus = PartFocus(pages, instance or instances[0])
            else:
                alone = self.drafts.load_part_alone(tab.device, part)
                if alone is None:
                    return
                focus = PartFocus(alone, alone.part_instances(part)[0])
        except ValueError as ex:
            self.status.failed.emit(f"Editing the part {part.name}", str(ex))
            return
        self.activate_tab(self._open_part_tab(tab, part, focus))

    def _open_part_tab(self, tab: Tab, part: Path, focus: PartFocus, after: Optional[Tab] = None) -> PartTab:
        """
        A part tab of the device of a loaded tab, next to the active tab (or `after`), not activated.
        :param part: resolved
        """
        opened = self._open_part(tab.name, part, focus, after)
        # what was loaded of the device is shared by its tabs
        opened.device, opened.loaded, opened.pages_data, opened.session_key = (
            tab.device,
            tab.loaded,
            tab.pages_data,
            tab.session_key,
        )
        opened.editor.set_show_page(False)
        opened.editor.set_data(session=focus.session, pages_data=tab.pages_data, focus=focus)
        # a part tab is for editing the part
        opened.editor.set_edit_mode(True)
        self._update_model()
        return opened

    def _show_part_tab(self, tab: PartTab, session: PlateSession, page: Optional[int]) -> bool:
        """
        Show a part tab again after its device was loaded (again). The part goes on in the instance at the same place, or
        in its first one; a part on its own without changes follows its file on disk. A part that isn't included anymore
        closes its tab.
        :return: whether the tab is still open
        """
        focus = tab.focus
        if tab.alone:
            if not focus.session.is_dirty:
                self._reload_part_alone(tab, show=False)
            focus = tab.focus
            focus.session.device = tab.device
        elif focus.session is not session or not focus.is_active:
            # the draft was loaded anew (reverted), or doesn't include the instance anymore
            description = focus.describe() if focus.session is not session and focus.is_active else None
            instances = session.part_instances(tab.part)
            instance = next((i for i in instances if session.describe_instance(i) == description), None)
            instance = instance or next(iter(instances), None)
            if instance is None:
                self.status.failed.emit(f"Editing the part {tab.part.name}", "no page of the device includes it anymore")
                self.close_tab(tab)
                return False
            focus.close()
            focus = tab.focus = PartFocus(session, instance)
        tab.editor.set_data(session=focus.session, pages_data=tab.pages_data, page=page, focus=focus)
        return True

    def _reload_part_alone(self, tab: PartTab, show: bool = True):
        """Load the part of a part tab on its own again from disk (its changes are discarded)."""
        alone = self.drafts.load_part_alone(tab.device, tab.part)
        if alone is None:
            return
        tab.focus.close()
        tab.focus = PartFocus(alone, alone.part_instances(tab.part)[0])
        if show:
            tab.editor.set_data(session=alone, pages_data=tab.pages_data, focus=tab.focus)
            self._update_model()

    # --- the tabs of the last session ---

    def _restore_tabs(self, devices: List[Device]) -> bool:
        """
        Open the tabs of the last session again, with the one that was active. Tabs of devices and parts that don't exist
        anymore are skipped. The part tabs open once their device is loaded (see `_restore_part_tabs`), with the tab of the
        pages of their device, also if that one was closed. Live preview stays off.
        :return: whether a tab was opened
        """
        session = self.ui_session.session
        saved = session.open_tabs
        active = saved[session.active_tab] if session.active_tab is not None and 0 <= session.active_tab < len(saved) else None
        names = {device.name for device in devices}
        restored = []
        for entry in saved:
            if entry.device not in names:
                LOGGER.info(f"Not opening the tab of {entry.device} of the last session: the device doesn't exist anymore")
            elif entry.part is not None and not (self.config.cfg_root / entry.part).is_file():
                LOGGER.info(f"Not opening the tab of {entry.part} of the last session: the part doesn't exist anymore")
            else:
                restored.append(entry)
        if not restored:
            return False
        for entry in restored:
            if entry.part is not None:
                self._parts_to_restore.setdefault(entry.device, []).append(entry)
        self._part_to_activate = active if active in restored and active.part is not None else None
        for entry in restored:
            if self.find(entry.device) is None:
                self.openDevice(entry.device)
        if active in restored:
            self.activate_tab(self.find(active.device))
            # its part tab, if its device was loaded already (e.g. at once in tests)
            part = (
                None if active.part is None else self.find_part(active.device, (self.config.cfg_root / active.part).resolve())
            )
            if part is not None:
                self.activate_tab(part)
        self._remember_tabs()
        return True

    def _restore_part_tabs(self, name: str):
        """Open the part tabs of the last session of a device that was loaded (see `_restore_tabs`)."""
        entries = self._parts_to_restore.pop(name, [])
        tab = self.find(name)
        for entry in entries:
            part = (self.config.cfg_root / entry.part).resolve()
            pages = self.drafts.sessions[tab.session_key]
            if self.find_part(name, part) is not None:
                continue
            if pages.component_at(part) is not None:
                LOGGER.info(f"Not opening the tab of {entry.part} of the last session: it is a page file of {name} now")
                continue
            instances = pages.part_instances(part)
            if instances:
                instance = next((i for i in instances if pages.describe_instance(i) == entry.instance), instances[0])
                focus = PartFocus(pages, instance)
            else:
                alone = self.drafts.load_part_alone(tab.device, part)
                if alone is None:
                    continue
                focus = PartFocus(alone, alone.part_instances(part)[0])
            opened = self._open_part_tab(tab, part, focus, after=self.of_device(name)[-1])
            # unless the user chose another tab while the device was loading
            if entry is self._part_to_activate and self.active is tab:
                self.activate_tab(opened)
        if entries:
            self._on_tabs_changed()

    def _skip_parts_to_restore(self, name: str, reason: str):
        """The part tabs of the last session of a device can't be opened (see `_restore_tabs`)."""
        for entry in self._parts_to_restore.pop(name, []):
            LOGGER.info(f"Not opening the tab of {entry.part} of the last session: {reason}")
        self._remember_tabs()

    def _remember_tabs(self):
        """The open tabs and the active one are opened again on the next start (not before those of the last one are opened)."""
        if self._restore_selection or self._parts_to_restore:
            return
        tabs = [self._tab_session(tab) for tab in self.tabs]
        active = None if self.active is None else self.tabs.index(self.active)
        session = self.ui_session.session
        if (session.open_tabs, session.active_tab) != (tabs, active):
            session.open_tabs, session.active_tab = tabs, active
            self.ui_session.save()

    def _tab_session(self, tab: Tab) -> TabSession:
        if not tab.is_part:
            return TabSession(tab.name)
        instance = tab.focus.describe() if tab.focus.is_active and not tab.alone else None
        return TabSession(tab.name, relative(tab.part, self.config.cfg_root), instance)

    def _on_tabs_changed(self):
        self._remember_tabs()
        self.stateChanged.emit("")

    def _on_editor_state_changed(self, editor: EditorState):
        """What an editor shows changed (e.g. the instance of a part tab), also in the background."""
        tab = self.tab_of(editor)
        if tab is not None:
            self._remember_tabs()
        self.stateChanged.emit("" if tab is None else tab.name)

    # --- the config directory ---

    def _on_config_state(self):
        """The config directory was analyzed (again): open the tabs of the last session the first time."""
        self.messageChanged.emit()
        if self.config.state not in ("ready",):
            return
        devices = self.config.devices
        restore, self._restore_selection = self._restore_selection, False
        if self.active is not None:
            return
        if restore and self._restore_tabs(devices):
            return
        # a session without tabs (of an older version, or each was skipped): its device
        name = self.ui_session.session.selected_device if restore else None
        if name is not None and any(device.name == name for device in devices):
            self.openDevice(name)

    def stop(self):
        """The window closes: every tab lets go of its plate."""
        for tab in list(self.tabs):
            self.plates.close(tab.name, tab)

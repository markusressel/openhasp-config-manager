"""
Loading the devices of the tabs, and what a change on disk does to their drafts (a part of `Tabs`, which it is mixed
into): a draft without changes follows the files quietly (same page), a draft with changes is never replaced (the
`DiskChanges` banner offers to reload it), a tab in the background follows them when it is shown again. Ported from
`MainWindow` (`_load_device`, `select_device`, `_on_config_changed`, `_apply_changes_to_draft`, `_reload_changed_files`,
`reload_draft`).
"""

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Dict, List, Optional, Set

from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot

from openhasp_config_manager.gui.domain.draft.files import LoadedDevice
from openhasp_config_manager.gui.domain.draft.pages_data import OpenHaspDevicePagesData
from openhasp_config_manager.gui.qtcore.operations import error_text
from openhasp_config_manager.gui.quick.shared.drafts import SessionKey

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.shared.tabs import Tab, Tabs

LOGGER = logging.getLogger(__name__)


def file_list_text(paths: List[str], limit: int = 3) -> str:
    """:return: e.g. "a, b, c and 2 more" """
    shown = ", ".join(paths[:limit])
    return shown if len(paths) <= limit else f"{shown} and {len(paths) - limit} more"


class DiskChanges(QObject):
    """The banner above the preview: files changed on disk that the draft of the active tab (which has changes) shows."""

    changed = pyqtSignal()

    def __init__(self, tabs: "Tabs"):
        super().__init__(tabs)
        self._tabs = tabs
        # relative to the config directory
        self.paths: List[str] = []
        self._shown = False

    @pyqtProperty(bool, notify=changed)
    def shown(self) -> bool:
        return self._shown

    @pyqtProperty(str, notify=changed)
    def text(self) -> str:
        return f"Changed on disk since this draft was loaded: {file_list_text(self.paths)}" if self._shown else ""

    @pyqtSlot()
    def reload(self):
        """*Reload from disk*: the draft of the active tab is dropped and loaded again."""
        self._tabs.reload_draft()

    @pyqtSlot()
    def keep(self):
        """*Keep my changes*."""
        self.hide()

    def show(self, paths: List[str]):
        self.paths, self._shown = paths, True
        self.changed.emit()

    def hide(self):
        if self._shown:
            self._shown = False
            self.changed.emit()


class TabLoading:
    """Loading for `Tabs` (see the module); uses its attributes."""

    def _init_loading(self: "Tabs"):
        # the page to show after a draft was reloaded (saved or reverted), per session key
        self.page_after_reload: Dict[SessionKey, int] = {}
        # a reload after files changed on disk is running, and more changed meanwhile
        self._reloading_changes: Optional[Set[Path]] = None
        self._changes_during_reload: Set[Path] = set()

    # --- loading ---

    def load_device(self: "Tabs", name: str):
        """Load the pages of a device in the background for its tabs, showing that it loads."""
        for tab in self.of_device(name):
            # the editors keep their page (hidden meanwhile), to go on with them
            tab.device = None
            tab.loaded = None
            tab.message = {
                "kind": "loading",
                "icon": "",
                "title": f"Loading {name}…",
                "text": "Rendering the templates of the device's pages",
                "actions": [],
            }
        self.messageChanged.emit()

        def __on_success(loaded: LoadedDevice):
            if not self.of_device(name):
                # the tabs of the device were closed in the meantime
                return
            try:
                self.show_loaded(loaded)
            except Exception as ex:
                LOGGER.exception(f"Could not load {name}")
                __on_error(ex)

        def __on_error(ex: Exception):
            if not self.of_device(name):
                return
            self._skip_parts_to_restore(name, "the device can't be loaded")
            self.config.set_load_error(name, ex)
            for tab in self.of_device(name):
                tab.message = {
                    "kind": "error",
                    "icon": "alert-circle-outline",
                    "title": f"Could not load {name}",
                    "text": error_text(ex),
                    "actions": [{"id": "retry", "text": "Retry", "icon": "refresh"}],
                }
            self.messageChanged.emit()
            self.stateChanged.emit(name)

        self.config.load_device(name, __on_success, __on_error)

    def show_loaded(self: "Tabs", loaded: LoadedDevice, keep_view: bool = False, tab: Optional["Tab"] = None):
        """
        Show a loaded device in its tabs (of its pages, and of its parts). Raises if the pages can't be rendered, before
        anything changed.

        :param keep_view: the same device is loaded again: don't fit the zoom
        :param tab: the tab the device was loaded for, which shows the page after a reload (see `page_after_reload`); the
            active one by default
        """
        tab = tab or self.active
        name = loaded.device.name
        pages_data = OpenHaspDevicePagesData(
            device=loaded.device,
            name=loaded.cmd_component.name,
            jsonl_components=loaded.jsonl_components,
            part_includers=loaded.part_includers,
        )
        key, session = self.drafts.session_for(loaded, pages_data.name)
        self.config.clear_load_error()
        # each open device keeps its connection, also in the background
        self.plates.get(name).set_device(loaded.device)
        page_after_reload = self.page_after_reload.pop(key, None)
        for shown in self.of_device(name):
            editor = shown.editor
            # a new tab, which has no page to go on with
            fresh = editor.session is None
            page = None if fresh else editor.current_index
            shown.device = loaded.device
            shown.loaded = loaded
            shown.message = None
            shown.session_key = key
            shown.pages_data = pages_data
            # the tab shows the files as they are now
            shown.changed_files = set()
            if shown.is_part:
                if not self._show_part_tab(shown, session, page=page):
                    continue
            else:
                if shown is tab and page_after_reload is not None:
                    page = page_after_reload
                editor.set_data(session=session, pages_data=pages_data, page=page)
            if (shown is tab or fresh) and not keep_view:
                editor.fitRequested.emit()
        self._update_model()
        self._restore_part_tabs(name)
        self.messageChanged.emit()
        self.deviceLoaded.emit(name, loaded.device)
        self.stateChanged.emit(name)

    def reload_draft(self: "Tabs"):
        """Drop the draft of the active tab (or of the part on its own) and load it from disk, on the same page."""
        tab = self.active
        self.diskChanges.hide()
        if tab is None:
            return
        if tab.is_part and tab.alone:
            self._reload_part_alone(tab)
            return
        # its files (also those other devices show) are as on disk afterwards
        self.drafts.discard(tab.session_key)
        self.page_after_reload[tab.session_key] = tab.editor.current_index
        self.load_device(tab.name)

    # --- changes on disk ---

    def _on_config_changed(self: "Tabs", paths: Set[Path]):
        """
        Files changed in the config directory (not by the app). A draft without changes follows them. A draft with changes is
        never replaced: the user chooses in a banner (Save detects the same conflict too, but only when it is too late).
        """
        self.mark_changed_in_background(paths)
        self.apply_changes_to_draft(paths)

    def reload_files(self: "Tabs", paths: Set[Path]):
        """Files changed by the app itself (e.g. a file operation, the text editor): the pages follow them."""
        paths = {path.resolve() for path in paths}
        self.mark_changed_in_background(paths)
        self.apply_changes_to_draft(paths)

    def mark_changed_in_background(self: "Tabs", paths: Set[Path]):
        """Files changed that the devices of tabs in the background may show: they follow them when they are shown again."""
        for tab in self.tabs:
            if tab is not self.active and tab.device is not None:
                tab.changed_files |= {path for path in paths if self.config.affects(tab.device, path)}

    def apply_changes_to_draft(self: "Tabs", paths: Set[Path]):
        """Files changed that the pages are made of: reload them, or offer to if the draft has changes of its own."""
        if self._reloading_changes is not None:
            self._changes_during_reload |= paths
            return
        session = self.session
        tab = self.active
        if session is not None and session.is_dirty:
            self._show_disk_changes(paths)
        elif tab is None:
            self.config.reload()
        elif tab.device is None:
            # still loading the device (or it failed): load again
            self.load_device(tab.name)
        else:
            self._reload_changed_files(paths)

    def _show_disk_changes(self: "Tabs", paths: Set[Path]):
        """Offer to reload, if the changes can affect the device of the draft."""
        affecting = sorted(path for path in paths if self.config.affects(self.active.device, path))
        if affecting:
            self.diskChanges.show([self.config.relative(path) for path in affecting])
            self.stateChanged.emit(self.active.name)

    def _reload_changed_files(self: "Tabs", paths: Set[Path]):
        """Load the device again, in the background and without leaving the editor: the page stays."""
        tab = self.active
        name = tab.name
        self._reloading_changes = paths
        self._changes_during_reload = set()
        key = tab.session_key
        self.page_after_reload[key] = tab.editor.current_index

        def __finish():
            more, self._reloading_changes, self._changes_during_reload = self._changes_during_reload, None, set()
            if more:
                self._on_config_changed(more)

        def __on_success(loaded: LoadedDevice):
            changes = self._reloading_changes
            __finish()
            if tab not in self.tabs or tab.device is None:
                self.page_after_reload.pop(key, None)
                return  # closed or loading again in the meantime
            if tab is not self.active:
                # another tab was chosen in the meantime: this one follows the files when it is shown again
                self.page_after_reload.pop(key, None)
                tab.changed_files |= changes
                return
            if self.session.is_dirty:
                # edited while loading: keep the draft
                self.page_after_reload.pop(key, None)
                self._show_disk_changes(changes)
                return
            try:
                self.show_loaded(loaded, keep_view=True, tab=tab)
            except Exception as ex:
                LOGGER.exception(f"Could not reload {name}")
                __show_error(ex)
                return
            names = sorted(self.config.relative(path) for path in changes)
            self.status.succeeded.emit(f"Reloaded {name}, changed on disk: {', '.join(names[:3])}")

        def __on_error(ex: Exception):
            __finish()
            __show_error(ex)

        def __on_stale():
            # loaded anew in the meantime
            __finish()
            self.page_after_reload.pop(key, None)

        def __show_error(ex: Exception):
            # e.g. a file that is half written: stay with what is shown, the next change loads again
            self.page_after_reload.pop(key, None)
            self.config.set_load_error(name, ex)
            self.status.failed.emit(f"Reloading {name} after a change on disk", error_text(ex))

        self.config.load_device(name, __on_success, __on_error, fresh=False, on_stale=__on_stale)

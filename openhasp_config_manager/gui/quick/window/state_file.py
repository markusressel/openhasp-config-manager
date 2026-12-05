"""
The state file of the window in Qt Quick (`<config dir>/.openhasp-config-manager/gui-state.json`, format in `README` of
`gui/domain/gui_state.py`): `collect_gui_state` is the port of `gui/qt/window/gui_state_collector.py` (same format, same
`SCHEMA_VERSION`), `StateFile` writes it with the `GuiStatePublisher` both windows share whenever the shared state, the
status or the text editor changed, and the images of the plates next to it (`app.preview.render_png`).
"""

import os
import shlex
from importlib import metadata
from typing import TYPE_CHECKING, Any, Callable, Dict, List, Optional

from PyQt6.QtCore import QObject

from openhasp_config_manager.gui.domain.gui_state import (
    SCHEMA_VERSION,
    GuiStateFile,
    PreviewTab,
    describe_connection,
    describe_device,
    describe_problems,
    describe_tabs,
    now,
)
from openhasp_config_manager.gui.qtcore.window.gui_state_publisher import GuiStatePublisher

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App


def collect_gui_state(app: "App", running: bool = True) -> Dict[str, Any]:
    """The state for the state file (see `GuiStateFile`), as the window of `app` is now."""
    tabs = app.tabs
    root = app.config.cfg_root
    tab = tabs.active
    session = tabs.session
    device = None
    problems: List[Dict[str, Any]] = []
    if tab is not None and session is not None and tab.editor.session is session and session.is_loaded:
        editor = tab.editor
        device = describe_device(
            session,
            tab.device,
            cmd=tab.session_key[1],
            page=editor.current_index,
            edit_mode=editor.edit_mode,
            live_preview=editor.plate.live,
            selection=list(editor.selected),
            target_component=editor.target_component,
            config_dir=root,
            part_focus=editor.part_focus,
        )
        problems = describe_problems(session, editor.problems, root, app.config.devices)
    return {
        "schema": SCHEMA_VERSION,
        "app": "openhasp-config-manager",
        "version": metadata.version("openhasp-config-manager"),
        "running": running,
        "pid": os.getpid(),
        "updated": now(),
        "config_dir": str(root),
        "check_command": f"openhasp-config-manager check -c {shlex.quote(str(root))} --json",
        "preview_command": f"openhasp-config-manager preview -c {shlex.quote(str(root))}",
        "devices": [device.name for device in app.config.devices],
        **describe_tabs(_preview_tabs(app), None if tab is None else tabs.tabs.index(tab), root),
        "device": device,
        "editor": app.code.state(),
        "problems": problems,
        "load_error": app.config.load_error,
        "files_changed_on_disk": list(tabs.diskChanges.paths) if tabs.diskChanges.shown else [],
        "connection": describe_connection(app.plates.active_connection.status),
        "last_operation": app.statusBar.last_operation,
    }


def _preview_tabs(app: "App") -> List[PreviewTab]:
    result = []
    for tab in app.tabs.tabs:
        loaded = tab.device is not None and tab.editor.session is not None
        result.append(
            PreviewTab(
                device=tab.name,
                part=tab.part if tab.is_part else None,
                instance=tab.focus.describe() if tab.is_part and tab.focus.is_active else None,
                alone=tab.is_part and tab.alone,
                page=tab.editor.current_index if loaded else None,
                connection=app.plates.get(tab.name).status,
                live_preview=app.plates.is_live(tab.name),
                unsaved=tab.dirty,
            )
        )
    return result


def plate_images(app: "App") -> Dict[str, Callable[[], Optional[bytes]]]:
    """
    What renders the image of the plate of each open device: as the tab of the device that was active last shows it (the
    one Live preview sends), once the device is loaded.
    """
    result = {}
    for name in app.plates.names:
        view = app.plates.link(name).view
        tab = None if view is None else app.tabs.tab_of(view)
        if tab is not None and tab.device is not None and view.session is not None:
            result[name] = lambda view=view: app.preview.render_png(view)
    return result


class StateFile(QObject):
    """Writes the state file while the window runs (see the module); `stop` writes the last one (not running)."""

    def __init__(self, app: "App", parent: Optional[QObject] = None):
        super().__init__(parent)
        self._app = app
        self._publisher = GuiStatePublisher(
            GuiStateFile(app.config.cfg_root),
            lambda running=True: collect_gui_state(app, running),
            previews=lambda: plate_images(app),
            parent=self,
        )
        self._connections = [
            (app.tabs.stateChanged, self._on_tab_state),
            (app.tabs.activeChanged, self._request),
            (app.tabs.tabsChanged, self._request),
            (app.tabs.diskChanges.changed, self._request),
            (app.config.stateChanged, self._request),
            (app.config.devicesChanged, self._request),
            (app.config.loadErrorChanged, self._request),
            (app.plates.connectionChanged, self._request),
            (app.plates.liveChanged, self._request),
            (app.status.succeeded, self._request),
            (app.status.failed, self._request),
            (app.code.stateChanged, self._request),
        ]
        for signal, slot in self._connections:
            signal.connect(slot)
        self._stopped = False
        self._publisher.request()

    def request(self, device: Optional[str] = None):
        """The state changed; `device`: one whose image may have changed too."""
        self._publisher.request(device)

    def stop(self):
        """The window closes: the last state (not running), and no more writes."""
        if self._stopped:
            return
        self._stopped = True
        for signal, slot in self._connections:
            signal.disconnect(slot)
        self._publisher.stop()

    def _request(self, *_):
        self._publisher.request()

    def _on_tab_state(self, name: str):
        # what an editor shows changed: the image of its device too
        self._publisher.request(name or None)

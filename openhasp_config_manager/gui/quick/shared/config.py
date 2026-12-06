"""
The config directory the window edits (`app.config`): its devices (analyzed in the background), loading a device, the
watcher of changes on disk (those the app wrote itself filtered out, `OwnWrites`), and the last error of a load for the
state file. What to do about a change on disk is decided by `Tabs`. `switch_to` asks for another config directory: the
window of this one closes, and one of the other opens (`gui/quick/launch.py`).
"""

import asyncio
import logging
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot

from openhasp_config_manager.const import DEVICES_FOLDER_NAME
from openhasp_config_manager.gui.domain.config_changes import OwnWrites
from openhasp_config_manager.gui.domain.draft import files
from openhasp_config_manager.gui.domain.draft.files import LoadedDevice
from openhasp_config_manager.gui.domain.gui_state import now
from openhasp_config_manager.gui.qtcore.async_bridge import run_async
from openhasp_config_manager.gui.qtcore.operations import error_text
from openhasp_config_manager.manager import ConfigManager
from openhasp_config_manager.openhasp_client.model.device import Device

LOGGER = logging.getLogger(__name__)

Background = Callable[[Callable[[], Any], Callable[[Any], None], Callable[[Exception], None]], None]
"""Runs work that takes long (rendering a device) without blocking the window, then calls back in the main thread."""

LOADING, READY, ERROR, EMPTY = "loading", "ready", "error", "empty"


def in_thread(work: Callable[[], Any], on_success: Callable[[Any], None], on_error: Callable[[Exception], None]) -> None:
    """The `Background` of the app: in a worker thread of the asyncio loop (`run_async`)."""

    async def __work():
        return await asyncio.to_thread(work)

    run_async(__work(), on_success=on_success, on_error=on_error)


def at_once(work: Callable[[], Any], on_success: Callable[[Any], None], on_error: Callable[[Exception], None]) -> None:
    """A `Background` for tests: the work runs right away, in the main thread."""
    try:
        result = work()
    except Exception as ex:
        on_error(ex)
        return
    on_success(result)


class ConfigDirectory(QObject):
    """See the module."""

    devicesChanged = pyqtSignal()
    # LOADING, READY (with devices), EMPTY (no devices), ERROR (the directory can't be analyzed)
    stateChanged = pyqtSignal()
    # (Set[Path], resolved): files changed on disk, not by the app
    changedOnDisk = pyqtSignal(object)
    # (Set[Path], resolved): files the app wrote (Save, the text editor, file operations)
    written = pyqtSignal(object)
    # `load_error` changed
    loadErrorChanged = pyqtSignal()
    # (Path): the window should edit another config directory (`switch_to`)
    switchRequested = pyqtSignal(object)

    def __init__(
        self,
        config_manager: ConfigManager,
        background: Background = in_thread,
        watch: bool = True,
        parent: Optional[QObject] = None,
    ):
        """:param watch: follow changes on disk (`changedOnDisk`); tests that don't need it leave it off"""
        super().__init__(parent)
        self.config_manager = config_manager
        self.cfg_root = Path(config_manager.cfg_root).resolve()
        self.devices: List[Device] = []
        # what the app wrote itself (Save), to tell its own file changes from those of others
        self.own_writes = OwnWrites()
        # why the config directory or a device couldn't be loaded last, for the state file (None after a load)
        self.load_error: Optional[Dict[str, Any]] = None
        self._background = background
        self._watch = watch
        self._watcher = None
        self._state = LOADING
        self._error_text = ""
        # counts the loads of each device (by its name): the result of an older one is dropped
        self._generations: Dict[str, int] = {}

    def start(self):
        """Analyze the directory, and follow its changes on disk."""
        self.reload()
        if self._watch:
            from openhasp_config_manager.gui.qtcore.config_watcher import ConfigWatcher

            output_root = Path(self.config_manager.output_root).resolve()
            self._watcher = ConfigWatcher(self.cfg_root, ignored_roots=[output_root], parent=self)
            self._watcher.changed.connect(self._on_changed)
            self._watcher.start()

    def stop(self):
        if self._watcher is not None:
            self._watcher.stop()
            self._watcher = None

    # --- QML ---

    @pyqtProperty(str, constant=True)
    def path(self) -> str:
        return str(self.config_manager.cfg_root)

    @pyqtProperty("QStringList", notify=devicesChanged)
    def deviceNames(self) -> List[str]:
        return sorted(device.name for device in self.devices)

    @pyqtProperty(str, notify=stateChanged)
    def state(self) -> str:
        return self._state

    @pyqtProperty(str, notify=stateChanged)
    def errorText(self) -> str:
        """Why the directory can't be analyzed (state ERROR), else ""."""
        return self._error_text

    @pyqtSlot()
    def reload(self):
        """Analyze the config directory in the background (was `load_plates`): its devices."""
        self._set_state(LOADING, "")
        self._background(self.config_manager.analyze, self._on_analyzed, self._on_analysis_failed)

    def _on_analyzed(self, devices: List[Device]):
        self.set_devices(devices)
        self._set_state(READY if devices else EMPTY, "")

    def _on_analysis_failed(self, ex: Exception):
        self.set_load_error(None, ex)
        self._set_state(ERROR, f"{self.config_manager.cfg_root}\n\n{error_text(ex)}")

    def _set_state(self, state: str, error: str):
        if (state, error) != (self._state, self._error_text) or state == LOADING:
            self._state, self._error_text = state, error
            self.stateChanged.emit()

    def switch_to(self, path: Path):
        """
        Edit the config directory `path` instead (a config directory, see `config_dirs.config_dir_problem`): the window of
        this one closes without asking (ask about unsaved changes first), with its tabs, connections and Live preview.
        """
        self.switchRequested.emit(path)

    # --- devices ---

    def set_devices(self, devices: List[Device]):
        """The devices as a load found them (also the load of one device finds all of them)."""
        self.devices = devices
        self.devicesChanged.emit()

    def device(self, name: str) -> Optional[Device]:
        return next((device for device in self.devices if device.name == name), None)

    @property
    def devices_dir(self) -> Path:
        return Path(self.config_manager.cfg_root, DEVICES_FOLDER_NAME)

    def generation(self, name: str) -> int:
        """How often a device was loaded (see `load_device`)."""
        return self._generations.get(name, 0)

    def load_device(
        self,
        name: str,
        on_success: Callable[[LoadedDevice], None],
        on_error: Callable[[Exception], None],
        fresh: bool = True,
        on_stale: Optional[Callable[[], None]] = None,
    ) -> int:
        """
        Load (render) a device in the background. A result is dropped (`on_stale`) if the device was loaded anew meanwhile.

        :param fresh: a new load, which makes earlier ones stale; False for one that is stale itself if a new one starts
        :return: the generation of the load
        """
        if fresh:
            self._generations[name] = self.generation(name) + 1
        generation = self.generation(name)

        def __success(loaded: LoadedDevice):
            if generation != self.generation(name):
                if on_stale is not None:
                    on_stale()
                return
            self.set_devices(loaded.devices)
            on_success(loaded)

        def __error(ex: Exception):
            if generation != self.generation(name):
                if on_stale is not None:
                    on_stale()
                return
            on_error(ex)

        self._background(lambda: files.load_device(self.config_manager, name), __success, __error)
        return generation

    # --- errors ---

    def set_load_error(self, device: Optional[str], ex: Exception):
        self.load_error = {"device": device, "message": error_text(ex), "time": now()}
        self.loadErrorChanged.emit()

    def clear_load_error(self):
        if self.load_error is not None:
            self.load_error = None
            self.loadErrorChanged.emit()

    # --- files ---

    def wrote(self, path: Path, text: str):
        """The app wrote a file (Save, the text editor, a file operation): not a change by someone else."""
        path = path.resolve()
        self.own_writes.written(path, text)
        self.written.emit({path})

    def affects(self, device: Device, path: Path) -> bool:
        """:return: whether a changed file can change the pages of a device: a file of it, or one outside of the devices"""
        return path.is_relative_to(device.path.resolve()) or not path.is_relative_to(self.cfg_root / DEVICES_FOLDER_NAME)

    def _on_changed(self, paths: Set[Path]):
        paths = self.own_writes.foreign(paths)
        if not paths:
            return
        LOGGER.info(f"Changed on disk: {', '.join(sorted(str(path) for path in paths))}")
        self.changedOnDisk.emit(paths)

    def relative(self, path: Path) -> str:
        return str(path.relative_to(self.cfg_root))

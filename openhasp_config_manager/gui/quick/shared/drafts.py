"""
The drafts of the window (`app.drafts`, Python only): the files as the drafts have them (`ConfigDraft`, shared by the
drafts of all devices: a file is loaded once) and one draft per (device, cmd component), which stays when the tabs of
its device close. Drafts of a part on its own (`load_part_alone`) belong to their part tab.
"""

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

from PyQt6.QtCore import QObject, pyqtSignal

from openhasp_config_manager.gui.domain.draft import files
from openhasp_config_manager.gui.domain.draft.config_draft import ConfigDraft
from openhasp_config_manager.gui.domain.draft.files import LoadedDevice
from openhasp_config_manager.gui.domain.draft.session import PlateSession
from openhasp_config_manager.gui.qtcore.operations import OperationStatus, error_text
from openhasp_config_manager.manager import ConfigManager
from openhasp_config_manager.openhasp_client.model.device import Device

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.shared.tabs import Tab

LOGGER = logging.getLogger(__name__)

SessionKey = Tuple[str, str]
"""(device name, cmd component): the Device objects are created anew on every load."""


class Drafts(QObject):
    """See the module."""

    # a draft was made, loaded again or discarded
    changed = pyqtSignal()

    def __init__(self, config_manager: ConfigManager, status: OperationStatus, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._config_manager = config_manager
        self._status = status
        self.config_draft = ConfigDraft()
        self.sessions: Dict[SessionKey, PlateSession] = {}

    def session_for(self, loaded: LoadedDevice, name: str) -> Tuple[SessionKey, PlateSession]:
        """
        The draft of a loaded device: a draft without changes follows the files on disk, one with changes is kept (Save
        detects conflicts). Raises if the pages can't be rendered, before anything changed.
        :param name: the name of the cmd component of the pages
        """
        key = (loaded.device.name, name)
        session = self.sessions.get(key) or PlateSession(device=loaded.device, config=self.config_draft)
        if not session.is_loaded or not session.is_dirty:
            session.load(loaded.components, loaded.renderer)
        session.device = loaded.device
        self.sessions[key] = session
        self.changed.emit()
        return key, session

    def discard(self, key: SessionKey):
        """Drop a draft: its files (also those other devices show) are as on disk afterwards."""
        self.sessions.pop(key).discard()
        self.changed.emit()

    def load_part_alone(self, device: Device, part: Path) -> Optional[PlateSession]:
        """:return: a draft of a part on its own (no page includes it); None if it can't be loaded (which is reported)"""
        try:
            component, renderer = files.load_part_alone(self._config_manager, device, part)
            session = PlateSession(device=device)
            session.load([component], renderer)
            if not session.part_instances(part):
                raise ValueError("it has no objects to show")
        except Exception as ex:
            LOGGER.exception(f"Could not show {part} on its own")
            self._status.failed.emit(f"Editing the part {part.name}", error_text(ex))
            return None
        return session

    def dirty_names(self, tabs: List["Tab"]) -> List[str]:
        """What has unsaved changes: the drafts of the devices, and those of the parts on their own of `tabs`."""
        names = [f"{device} ({cmd})" for (device, cmd), session in self.sessions.items() if session.is_dirty]
        for tab in tabs:
            if tab.is_part and tab.alone and tab.focus.session.is_dirty:
                names.append(f"{tab.part.name} (part)")
        return names

    @property
    def has_unsaved_files(self) -> bool:
        """Whether a file of a draft (of any device) has unsaved changes."""
        return bool(self.config_draft.dirty_paths)

import json
from pathlib import Path
from typing import List

from PyQt6.QtCore import QSettings

from openhasp_config_manager.gui.domain import config_dirs

KEY = "config_dirs/recent"
"""App-wide: JSON, the resolved paths of the recently opened config directories, the last one first."""


class RecentConfigDirs:
    """The recently opened config directories in QSettings (the choice is `gui/domain/config_dirs.py`)."""

    def __init__(self, settings: QSettings):
        self._settings = settings

    def paths(self) -> List[str]:
        """:return: every remembered directory, also gone ones, the last one first"""
        stored = self._settings.value(KEY, "[]")
        return json.loads(stored) if isinstance(stored, str) else []

    def openable(self) -> List[str]:
        """:return: the remembered directories that can still be opened"""
        return config_dirs.openable(self.paths())

    def remember(self, path: Path):
        """`path` was opened: the first of the list, the one opened on the next start."""
        self._settings.setValue(KEY, json.dumps(config_dirs.remember(self.paths(), path)))
        self._settings.sync()

"""The backend of the Files view (`app.files`): a stub until Phase 2 ports the tree and the file operations."""

from typing import TYPE_CHECKING

from openhasp_config_manager.gui.quick.engine import qml_file
from openhasp_config_manager.gui.quick.part import PartBackend

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App


class FilesBackend(PartBackend):
    name = "files"

    def __init__(self, app: "App"):
        super().__init__(app)
        app.toolWindows.provide("files_dock", qml_file("Ohcm.Files", "FilesView"))

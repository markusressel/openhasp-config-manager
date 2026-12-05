"""The backend of the Properties and the Page JSONL views (`app.properties`): a stub until Phase 2 ports them."""

from typing import TYPE_CHECKING

from openhasp_config_manager.gui.quick.engine import qml_file
from openhasp_config_manager.gui.quick.part import PartBackend

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App


class PropertiesBackend(PartBackend):
    name = "properties"

    def __init__(self, app: "App"):
        super().__init__(app)
        app.toolWindows.provide("properties_dock", qml_file("Ohcm.Properties", "PropertiesView"))
        app.toolWindows.provide("page_jsonl_dock", qml_file("Ohcm.Properties", "PageJsonlView"))

"""The preview items of the openHASP object types that only need `(obj_data, parent_widget)`, by their `obj` value (`btn` needs more)."""

from typing import Dict, Type

from openhasp_config_manager.gui.plate.items.arc import HaspArcItem
from openhasp_config_manager.gui.plate.items.bar import HaspBarItem
from openhasp_config_manager.gui.plate.items.base_object import HaspBaseObjectItem
from openhasp_config_manager.gui.plate.items.btnmatrix import HaspButtonMatrixItem
from openhasp_config_manager.gui.plate.items.checkbox import HaspCheckboxItem
from openhasp_config_manager.gui.plate.items.cpicker import HaspColorPickerItem
from openhasp_config_manager.gui.plate.items.dropdown import HaspDropdownItem
from openhasp_config_manager.gui.plate.items.editable_widget import EditableWidget
from openhasp_config_manager.gui.plate.items.gauge import HaspGaugeItem
from openhasp_config_manager.gui.plate.items.image import HaspImageItem
from openhasp_config_manager.gui.plate.items.label import HaspLabelItem
from openhasp_config_manager.gui.plate.items.led import HaspLedItem
from openhasp_config_manager.gui.plate.items.line import HaspLineItem
from openhasp_config_manager.gui.plate.items.linemeter import HaspLineMeterItem
from openhasp_config_manager.gui.plate.items.msgbox import HaspMessageBoxItem
from openhasp_config_manager.gui.plate.items.qrcode import HaspQrCodeItem
from openhasp_config_manager.gui.plate.items.roller import HaspRollerItem
from openhasp_config_manager.gui.plate.items.slider import HaspSliderItem
from openhasp_config_manager.gui.plate.items.spinner import HaspSpinnerItem
from openhasp_config_manager.gui.plate.items.switch import HaspSwitchItem
from openhasp_config_manager.gui.plate.items.tab import HaspTabItem
from openhasp_config_manager.gui.plate.items.tabview import HaspTabviewItem

ITEM_CLASSES: Dict[str, Type[EditableWidget]] = {
    "switch": HaspSwitchItem,
    "bar": HaspBarItem,
    "slider": HaspSliderItem,
    "label": HaspLabelItem,
    "img": HaspImageItem,
    "checkbox": HaspCheckboxItem,
    "arc": HaspArcItem,
    "dropdown": HaspDropdownItem,
    "roller": HaspRollerItem,
    "led": HaspLedItem,
    "spinner": HaspSpinnerItem,
    "linemeter": HaspLineMeterItem,
    "gauge": HaspGaugeItem,
    "line": HaspLineItem,
    "qrcode": HaspQrCodeItem,
    "obj": HaspBaseObjectItem,
    "tabview": HaspTabviewItem,
    "tab": HaspTabItem,
    "btnmatrix": HaspButtonMatrixItem,
    "msgbox": HaspMessageBoxItem,
    "cpicker": HaspColorPickerItem,
}

"""
The object types to add (`WidgetPicker`) in a small window: the list scrolls instead of making the preview taller, and its
scrollbar covers no button. Ported from `tests/gui/page_layout_editor/editing_test.py` (`TestWidgetPicker`).
"""

from PyQt6.QtCore import QPointF

from openhasp_config_manager.gui.domain.draft.page_objects import WIDGET_TYPES


def test_the_list_scrolls_and_its_buttons_fit_next_to_the_scrollbar(ui):
    # GIVEN: a small window in Edit mode
    ui.window.resize(900, 520)
    ui.click("previewButton_edit_mode")
    picker = ui.item("widgetPicker")
    buttons = [item for item in ui.all_items() if item.objectName().startswith("addObject_")]
    [bar] = [item for item in ui.all_items() if item.inherits("QQuickScrollBar") and _inside(item, picker)]

    # THEN: every type is offered, in a list that scrolls within the window
    assert len(buttons) == len(WIDGET_TYPES) > 20
    assert picker.height() <= ui.window.height()
    assert bar.isVisible() and float(bar.property("size")) < 1
    # the buttons show all of their content, and end before the scrollbar starts
    left_of_bar = bar.mapToItem(picker, QPointF(0, 0)).x()
    for button in buttons:
        assert button.width() >= button.implicitWidth()
        assert button.mapToItem(picker, QPointF(button.width(), 0)).x() <= left_of_bar


def _inside(item, ancestor) -> bool:
    parent = item.parentItem()
    while parent is not None:
        if parent is ancestor:
            return True
        parent = parent.parentItem()
    return False

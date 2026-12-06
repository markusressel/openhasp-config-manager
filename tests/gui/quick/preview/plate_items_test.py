"""
Drawing the objects of a page, through the plate of the preview in Qt Quick (`PlateHost`): the suites of the widget window's
preview that draw objects (`tests/gui/preview_items_test.py`, `preview_parity_test.py`, `preview_device_test.py`), run again
with `PlateHost` in place of `PagePreviewWidget`. The items are the same (`PlateObjects`), so this checks that the plate
gives them what the widget preview gives them: the scene, the nesting on tabs, `refresh_items`, image files, touches.
"""

import pytest

from tests.gui import preview_device_test, preview_items_test, preview_parity_test
from tests.gui.preview_device_test import test_the_preview_is_as_close_to_the_plate_as_it_was  # noqa: F401


@pytest.fixture(autouse=True)
def quick_plate(monkeypatch):
    """Every `PagePreviewWidget()` of the suites is the plate of the preview in Qt Quick."""
    from openhasp_config_manager.gui.qt.widgets.pagelayout import page_preview_layout
    from openhasp_config_manager.gui.quick.preview.plate import PlateHost

    monkeypatch.setattr(page_preview_layout, "PagePreviewWidget", PlateHost)


@pytest.fixture(scope="module")
def measured():
    """What `preview_device_test` collects for a new baseline: never written from here."""
    return {}


class TestItems(preview_items_test.TestPreviewItems):
    pass


class TestStates(preview_parity_test.TestStates):
    pass


class TestDefaultLook(preview_parity_test.TestDefaultLook):
    pass


class TestGeometry(preview_parity_test.TestGeometry):
    pass


class TestBox(preview_parity_test.TestBox):
    pass


class TestTextAndShapes(preview_parity_test.TestTextAndShapes):
    pass


class TestDrawingHelpers(preview_parity_test.TestDrawingHelpers):
    pass


def test_the_suites_draw_on_the_plate_of_qt_quick():
    """The monkeypatch reaches the suites: they make a `PlateHost`, not a widget."""
    from openhasp_config_manager.gui.quick.preview.plate import PlateHost

    _image, view = preview_device_test.render([{"obj": "btn", "x": 10, "y": 10, "w": 100, "h": 50}])

    assert isinstance(view, PlateHost)

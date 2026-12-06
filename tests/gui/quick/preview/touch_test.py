"""
Touching the plate in Interact mode, through the preview in Qt Quick (`PlateHost`): the suites of the widget window's
preview (`tests/gui/preview_touch/`), run again with the plate of Qt Quick in place of `PagePreviewWidget`. The items are
the same, so this checks that the plate gives them what the widget preview gives them: the finger, groups, commands,
lists, rollers, tabviews, message boxes, the color picker.
"""

import pytest

from tests.gui.preview_touch import buttons_test, color_picker_test, containers_test, helpers, lists_test


def plate(*objects: dict, mode=None):
    """The plate of the preview in Qt Quick, made like `helpers.preview` makes the widget one."""
    from openhasp_config_manager.gui.quick.preview.plate import PlateHost

    host = PlateHost()
    host.set_mode(mode or "interact")
    host.set_objects(list(objects))
    host.commands = []
    host.commandRequested.connect(host.commands.append)
    return host


@pytest.fixture(autouse=True)
def quick_plate(monkeypatch):
    for module in (helpers, buttons_test, color_picker_test, containers_test, lists_test):
        if hasattr(module, "preview"):
            monkeypatch.setattr(module, "preview", plate)


class TestTouch(buttons_test.TestPreviewTouch):
    pass


class TestLook(buttons_test.TestPreviewLook):
    pass


class TestButtonMatrix(buttons_test.TestPreviewButtonMatrix):
    pass


class TestMessageBox(containers_test.TestPreviewMessageBox):
    pass


class TestTabview(containers_test.TestPreviewTabview):
    pass


class TestDropdown(lists_test.TestPreviewDropdown):
    pass


class TestRoller(lists_test.TestPreviewRoller):
    pass


class TestColorPicker(color_picker_test.TestPreviewColorPicker):
    pass


class TestSelectorGroups(color_picker_test.TestPreviewSelectorGroups):
    pass

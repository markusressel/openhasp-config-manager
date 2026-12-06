"""
Flows of the whole window: a file clicked in the Files tree dims the objects of the other files on the plate, and
selecting an object of another file ends it. The drawn side of
`tests/gui/page_layout_editor/files_test.py::TestFiles::test_highlighting_a_file_dims_the_objects_of_the_other_files`
and `::test_selecting_an_object_of_another_file_ends_the_highlight` (`shared/files_test.py` checks the editor alone).
"""

from pathlib import Path

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from tests.gui.quick.preview.helpers import middle, plate_point
from tests.gui.quick.shared.part_tabs_test import two_devices
from tests.helpers import DEVICE_DIR

# a second file with an object on page 1, next to the title of page.jsonl
OTHER_ON_PAGE_1 = '{"page": 1, "id": 5, "obj": "label", "x": 200, "y": 10, "w": 60, "h": 20, "text": "Other"}\n'


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    root = two_devices(tmp_path)
    (root / DEVICE_DIR / "other.jsonl").write_text(OTHER_ON_PAGE_1)
    return root


def _dimmed(ui) -> list:
    host = ui.app.preview.view.host
    return sorted(item.obj_data.get("id") for item in host.editable_items() if item._dimmed)


def test_a_highlighted_file_dims_the_others_on_the_plate_until_an_object_of_another_is_selected(ui):
    editor = ui.app.tabs.editor
    ui.app.commands.trigger("edit_mode")
    ui.settle()
    assert _dimmed(ui) == []

    # WHEN: other.jsonl is clicked in the Files tree
    ui.click("fileRow_other.jsonl")

    # THEN: the objects of page.jsonl (its own and those of the part it includes) are dimmed on the plate
    assert _dimmed(ui) == [1, 20, 21, 30, 31]

    # WHEN: the title, an object of page.jsonl, is clicked on the plate
    title = next(obj for obj in editor.page_objects if obj.get("id") == 1)
    QTest.mouseClick(
        ui.window,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        plate_point(ui, *middle({**title, "w": 40, "h": 20})),
    )
    ui.settle()

    # THEN: the highlight ends, nothing is dimmed
    assert [obj.get("id") for obj in editor.selected] == [1]
    assert editor.highlighted_component is None
    assert _dimmed(ui) == []

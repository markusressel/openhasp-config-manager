"""
What is wrong with the objects of a page, in the preview in Qt Quick: the problems panel (`ProblemsPanel`) and the red
stripes over the part of an object outside of the screen. Ported from `tests/gui/page_layout_editor/view_test.py`
(`TestProblemsPanel`, `TestOutsideTheScreen`).
"""

from pathlib import Path

import pytest
from PyQt6.QtCore import QObject

from tests.gui.quick.support.editor_files import EDITOR_JSONL
from tests.gui.quick.preview.helpers import plate_point
from tests.gui.quick.shared.helpers import page_object
from tests.helpers import DEVICE_DIR, copy_test_config


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    """A copy of the test config whose device loads its home page and `editor.jsonl` (pages 1 and 9)."""
    return copy_test_config(
        tmp_path,
        {
            f"{DEVICE_DIR}/editor.jsonl": EDITOR_JSONL,
            f"{DEVICE_DIR}/boot.cmd": "run L:/home_page.jsonl\nrun L:/editor.jsonl\n",
        },
    )


def test_the_panel_lists_what_is_outside_of_the_screen_and_selects_it_on_click(ui):
    # GIVEN: Edit mode on page 9, nothing wrong
    editor = ui.app.tabs.editor
    editor.goToPage(9)
    ui.click("previewButton_edit_mode")
    assert not ui.shows("problemsPanel")
    obj = page_object(editor, 1)

    # WHEN
    editor.session.set_source_value(obj, "x", -20)
    ui.settle()

    # THEN
    assert ui.shows("problemsPanel")
    assert ui.text("problemsHeader") == "1 warning"

    # WHEN: the list is opened and its problem clicked (the stage is narrow here: the panel is above the zoom bar, which
    # covered its header before)
    ui.click("problemsHeader")
    rows = ui.window.findChild(QObject, "problemsList")
    ui.wait_until(lambda: rows.property("opened"))
    [row] = [item for item in ui.all_items() if item.objectName().startswith("problem_") and item.isVisible()]
    assert row.property("text") == "p9b1 is outside of the screen: left by 20 px"
    ui.click(row)

    # THEN
    assert editor.selected == [page_object(editor, 1)]

    # and it goes away when the object is back
    editor.session.set_source_value(page_object(editor, 1), "x", 0)
    ui.settle()
    ui.wait_until(lambda: not ui.shows("problemsPanel"))


def test_the_part_of_an_object_outside_the_screen_is_striped_red(ui):
    # GIVEN: a white object that sticks out of the right edge of the plate
    editor = ui.app.tabs.editor
    editor.goToPage(9)
    ui.settle()
    width = int(ui.app.preview.view.host.plate.width())
    editor.session.add_object(
        editor.session.components[0].key,
        {
            "page": 9,
            "id": 99,
            "obj": "btn",
            "x": width - 50,
            "y": 0,
            "w": 100,
            "h": 100,
            "bg_color": "#FFFFFF",
            "bg_grad_dir": 0,
            "border_width": 0,
        },
    )
    ui.app.preview.edit("zoom_fit")
    ui.settle()

    # WHEN
    image = ui.grab()
    outside = image.pixelColor(plate_point(ui, width + 8, 50))
    inside = image.pixelColor(plate_point(ui, width - 8, 50))

    # THEN: the stripes are red-ish, where the object is on the screen it is plain white
    assert outside.red() > outside.blue() + 20
    assert (inside.red(), inside.green(), inside.blue()) == (255, 255, 255)

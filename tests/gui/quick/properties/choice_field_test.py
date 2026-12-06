"""
The drop-down of the Properties view for a property that takes one of a few values, used with the mouse: its values with
their meaning, the current one, a value the plate doesn't take, what a choice writes, and its width. Ported from
`tests/gui/property_choice_editor_test.py` (the widget window's `_create_choice_editor`).
"""

import pytest
from PyQt6.QtCore import QPointF, Qt

from tests.gui.quick.shared.helpers import page_object
from tests.helpers import create_config_manager

DASH = " \N{EM DASH} "
JSONL = """{"page": 9, "id": 1, "obj": "label", "text": "A", "x": 10, "mode": "dots"}
{"page": 9, "id": 2, "obj": "obj", "x": 10, "y": 50, "bg_grad_dir": 0}
{"page": 9, "id": 3, "obj": "label", "text": "C", "x": 10, "y": 100, "mode": "dot"}
"""


@pytest.fixture
def editor_files():
    return {"devices/test_device/editor.jsonl": JSONL}


@pytest.fixture
def ui(async_loop, broker, make_ui, cfg):
    """The window with the test device open on page 9 in Edit mode (the Properties view opens with it)."""
    ui = make_ui(config_manager=create_config_manager(cfg))
    ui.app.tabs.openDevice("test_device")
    editor = ui.app.tabs.editor
    editor.go_to_page(9)
    editor.set_edit_mode(True)
    ui.settle()
    return ui


def _select(ui, obj_id: int):
    editor = ui.app.tabs.editor
    editor.select([page_object(editor, obj_id)])
    ui.settle()
    return ui.item("field_mode" if obj_id != 2 else "field_bg_grad_dir")


def _texts(combo) -> list:
    return [str(text) for text in combo.property("model")]


def _open_list(ui, combo):
    """Clicks the drop-down: :return: the rows of its open list"""
    ui.click(combo)
    ui.wait_until(lambda: ui.shows("combo_list"))
    listing = ui.item("combo_list")

    def rows():
        return [row for row in listing.property("contentItem").childItems() if row.property("text") is not None]

    ui.wait_until(lambda: len(rows()) == len(_texts(combo)))
    return sorted(rows(), key=lambda row: row.y())


def _choose(ui, combo, text_start: str):
    row = next(row for row in _open_list(ui, combo) if str(row.property("text")).startswith(text_start))
    ui.click(row)


def test_the_values_with_their_meaning_and_the_current_one(ui):
    combo = _select(ui, 1)

    assert [text.split(DASH)[0] for text in _texts(combo)] == ["expand", "break", "dots", "scroll", "loop", "crop"]
    assert str(combo.property("displayText")).startswith("dots" + DASH + "keep the size")
    # nothing is written while the list is made
    assert not ui.app.tabs.editor.session.is_dirty


def test_choosing_a_value_writes_it_with_its_type(ui):
    combo = _select(ui, 2)
    texts = _texts(combo)

    _choose(ui, combo, texts[2])

    source = ui.app.tabs.editor.session.source_of(page_object(ui.app.tabs.editor, 2))
    assert source["bg_grad_dir"] == 2 and isinstance(source["bg_grad_dir"], int)


def test_the_long_meanings_dont_widen_the_panel_but_show_in_the_open_list(ui):
    combo = _select(ui, 1)
    row = ui.item("row_property/mode")
    width = ui.item("row_property/text").width()

    rows = _open_list(ui, combo)

    # the field stays in its row, as wide as the other rows
    assert combo.mapToItem(row, QPointF(combo.width(), 0)).x() <= row.width() == width
    # the open list is as wide as its longest entry
    listing = ui.item("combo_list")
    widest = max(entry.implicitWidth() for entry in rows)
    assert widest > combo.width() and listing.width() >= widest
    ui.key(Qt.Key.Key_Escape)


def test_a_value_the_plate_doesnt_take_stays_and_is_marked(ui):
    combo = _select(ui, 3)

    assert len(_texts(combo)) == 7
    assert combo.property("displayText") == "dot" + DASH + "not a value the plate takes"

    _choose(ui, combo, "dots")

    assert ui.app.tabs.editor.session.source_of(page_object(ui.app.tabs.editor, 3))["mode"] == "dots"

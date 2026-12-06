"""
The suggestions of a template field in the Properties view, as they show: the matched characters marked, the value of a
variable as it is written (not as markup). Ported from `TestTemplateCompleter` of `tests/gui/openhasp_widgets_test.py`
(`suggestion_html` escaped the value); choosing a variable is `inspector_test.py` and `view_test.py`.
"""

import pytest
from PyQt6.QtGui import QFontMetricsF

from tests.gui.quick.properties.view_test import inside, popup, select
from tests.helpers import create_config_manager

MARKUP = "<b>bold</b> & <i>x</i>"


@pytest.fixture
def editor_files():
    return {
        "devices/test_device/editor.jsonl": '{"page": 9, "id": 1, "obj": "label", "text": "A", "x": 10}\n',
        "devices/test_device/markup.yaml": f'markup: "{MARKUP}"\n',
    }


@pytest.fixture
def ui(async_loop, broker, make_ui, cfg):
    ui = make_ui(config_manager=create_config_manager(cfg))
    ui.app.tabs.openDevice("test_device")
    editor = ui.app.tabs.editor
    editor.go_to_page(9)
    editor.set_edit_mode(True)
    ui.settle()
    return ui


def _labels(item):
    """Every item of a delegate that shows a text, in the order of the tree."""
    found = []
    for child in item.childItems():
        if child.property("text") is not None and child.inherits("QQuickText"):
            found.append(child)
        found.extend(_labels(child))
    return found


def test_a_suggestion_marks_the_matched_characters_and_shows_the_value_as_written(ui):
    # GIVEN
    select(ui, 1)
    ui.click(inside(ui, "property/text", "template"))
    ui.wait_until(ui.item("template_text").hasActiveFocus)

    # WHEN
    ui.type("mrkp")
    suggestions = popup(ui, "suggestions")
    ui.wait_until(lambda: suggestions.property("opened"))

    # THEN
    row = ui.item("suggestion_{{ markup }}")
    labels = _labels(row)
    parts = [(label.property("text"), label.property("font").bold()) for label in labels[:-1]]
    assert "".join(text for text, _bold in parts) == "{{ markup }}"
    assert [text for text, bold in parts if bold] == ["m", "rk", "p"]
    value = labels[-1]
    assert MARKUP in value.property("text")
    # drawn as the characters it has, not as bold and italic text
    plain = QFontMetricsF(value.property("font")).horizontalAdvance(value.property("text"))
    assert value.property("contentWidth") >= plain - 2


def test_choosing_a_variable_inserts_it_at_the_cursor_and_keeps_the_text(ui):
    select(ui, 1)
    inspector = ui.app.properties.inspector
    text = "Temp: {{ dev }} °C"

    done = inspector.complete(text, len("Temp: {{ dev"), "{{ device.ip }}")

    assert done == {"text": "Temp: {{ device.ip }} °C", "cursor": len("Temp: {{ device.ip")}

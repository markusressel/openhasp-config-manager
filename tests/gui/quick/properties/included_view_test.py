"""
The Properties of an included object in the window, by mouse and keyboard: the buttons that lead to the part and its
`!include`, typing into a var, adding a name with Enter and removing one. The logic behind them is tested without a
window in `inspector_test.py::TestIncludedObjects`; these are the ports of the clicks and typing of
`tests/gui/page_layout_editor/includes_test.py::TestIncludedObjects`.
"""

from pathlib import Path

import pytest
from PyQt6.QtCore import Qt

from tests.gui.quick.support.editor_files import DOT_INCLUDE, DOT_JSONL, EDITOR_JSONL
from tests.gui.quick.properties.view_test import select
from tests.gui.quick.shared.helpers import page_object
from tests.helpers import create_config_manager


@pytest.fixture
def editor_files():
    return {
        "common/parts/dot.jsonl": DOT_JSONL,
        "devices/test_device/editor.jsonl": EDITOR_JSONL + DOT_INCLUDE,
    }


@pytest.fixture
def ui(async_loop, broker, make_ui, cfg):
    """The window with the test device open on page 9 in Edit mode, the included p9b21 selected."""
    ui = make_ui(config_manager=create_config_manager(cfg))
    ui.app.tabs.openDevice("test_device")
    editor = ui.app.tabs.editor
    editor.go_to_page(9)
    editor.set_edit_mode(True)
    ui.settle()
    select(ui, 21)
    return ui


def _directive(ui):
    editor = ui.app.tabs.editor
    return editor.session.directive_of(page_object(editor, 21))


def test_the_buttons_lead_to_the_part_and_the_include(ui, cfg, monkeypatch):
    revealed = []
    monkeypatch.setattr(ui.app.shell, "reveal", lambda path, line: revealed.append((Path(path), line)))
    assert ui.shows("properties_readOnly")

    ui.click("properties_openPart")
    ui.click("properties_openInclude")

    assert revealed == [(cfg / "common/parts/dot.jsonl", 1), (cfg / "devices/test_device/editor.jsonl", 4)]


def test_typing_into_a_var_renders_the_instances_and_keeps_the_field(ui):
    editor = ui.app.tabs.editor
    field = ui.item("vars.prefix")

    ui.click(field)
    ui.type("#")

    assert (page_object(editor, 20)["text"], page_object(editor, 21)["text"]) == ("#20", "#21")
    assert ui.item("vars.prefix") is field and field.hasActiveFocus()
    assert editor.undoAction["text"] == "Undo Change vars.prefix of the !include"


def test_a_name_is_added_with_enter_and_removed_with_its_button(ui):
    editor = ui.app.tabs.editor

    # WHEN: a name and a value, Enter
    ui.click("vars new name")
    ui.type("unit")
    ui.click("vars new value")
    ui.type("°C")
    ui.key(Qt.Key.Key_Return)

    # THEN: added, with a field of its own; the fields to add are empty again
    assert _directive(ui)["vars"] == {"prefix": "", "unit": "°C"}
    ui.wait_until(lambda: ui.find("vars.unit") is not None)
    assert ui.text("vars new name") == "" and ui.text("vars new value") == ""
    assert editor.undoAction["text"] == "Undo Add vars.unit to the !include"

    # WHEN: the button of a name, and of the last one
    ui.click("remove vars.unit")
    ui.click("remove vars.prefix")

    # THEN: no vars left in the directive
    assert "vars" not in _directive(ui)
    ui.wait_until(lambda: ui.find("vars.prefix") is None)
    assert editor.undoAction["text"] == "Undo Remove vars.prefix from the !include"

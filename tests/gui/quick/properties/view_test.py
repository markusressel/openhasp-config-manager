"""
The Properties and Page JSONL views in the window: they show the selection and its fields, typing changes the draft,
the template field suggests variables, the color and icon pickers and the help card work. Screenshots with `OHCM_SHOTS`.
"""

import os
from pathlib import Path

import pytest
from PyQt6.QtCore import QObject, QPointF, Qt
from PyQt6.QtTest import QTest

from openhasp_config_manager.gui.domain.tokens import ThemeMode
from tests.gui.quick.support.editor_files import DOT_INCLUDE, DOT_JSONL, EDITOR_JSONL
from tests.gui.quick.shared.helpers import page_object
from tests.helpers import create_config_manager

SHOTS = os.environ.get("OHCM_SHOTS")
"""A directory to save screenshots of the tests into, to look at them."""

SLIDER = (
    '{"page": 9, "id": 3, "obj": "slider", "x": 10, "y": 100, "w": 200, "h": 20, "bg_color": "#FF0000", '
    '"mode": "normal", "hidden": false, "text_color": "{{ 1 }}"}\n'
)


@pytest.fixture
def editor_files():
    return {
        "common/parts/dot.jsonl": DOT_JSONL,
        "devices/test_device/editor.jsonl": EDITOR_JSONL + SLIDER + DOT_INCLUDE,
    }


@pytest.fixture
def open_ui(async_loop, broker, make_ui, cfg):
    """The window with the test device open on page 9 in Edit mode (the Properties view opens with it)."""

    def make(mode=ThemeMode.DARK):
        ui = make_ui(mode=mode, config_manager=create_config_manager(cfg))
        ui.app.tabs.openDevice("test_device")
        editor = ui.app.tabs.editor
        editor.go_to_page(9)
        editor.set_edit_mode(True)
        ui.settle()
        return ui

    return make


def select(ui, *ids):
    editor = ui.app.tabs.editor
    editor.select([page_object(editor, obj_id) for obj_id in ids])
    ui.settle()


def inside(ui, row: str, name: str):
    """The item named `name` in the row of the inspector named `row` (e.g. `property/text`)."""
    stack = [ui.item("row_" + row)]
    while stack:
        item = stack.pop()
        if item.objectName() == name:
            return item
        stack.extend(item.childItems())
    raise AssertionError(f"no {name!r} in the row {row!r}")


def popup(ui, name: str, items=None):
    """A popup of the view (no item of the tree: it is a QObject child of the item it is declared in), of `items` if given."""
    for item in items if items is not None else ui.all_items():
        found = item.findChild(QObject, name, Qt.FindChildOption.FindDirectChildrenOnly)
        if found is not None:
            return found
    raise AssertionError(f"no popup named {name!r}")


def shot(ui, name: str):
    if SHOTS:
        ui.grab(Path(SHOTS) / f"{name}.png")


@pytest.mark.parametrize("mode", [ThemeMode.DARK, ThemeMode.LIGHT])
def test_the_inspector_shows_the_selected_objects(open_ui, mode):
    ui = open_ui(mode)
    ui.app.toolWindows.open("page_jsonl_dock")
    ui.wait_until(lambda: ui.shows("properties_hint"))

    # an object with fields of every kind
    select(ui, 3)
    assert ui.text("properties_name") == "p9b3"
    assert ui.shows("field_x") and ui.shows("field_hidden") and ui.shows("swatch_bg_color") and ui.shows("template_text_color")
    assert len(ui.items("pageJsonl_line")) == 5
    shot(ui, f"properties_object_{mode}")

    # an included object
    select(ui, 21)
    assert ui.shows("properties_readOnly") and ui.shows("vars.prefix") and ui.shows("for.id")
    assert not ui.shows("properties_remove")
    shot(ui, f"properties_included_{mode}")

    # several
    select(ui, 1, 2)
    assert ui.shows("properties_multi") and ui.shows("properties_remove")
    shot(ui, f"properties_multi_{mode}")


def test_typing_changes_the_object_and_keeps_the_field(open_ui):
    ui = open_ui()
    select(ui, 1)
    field = ui.item("field_text")

    ui.click(field)
    ui.key(Qt.Key.Key_End)
    ui.type("bc")

    editor = ui.app.tabs.editor
    assert page_object(editor, 1)["text"] == "Abc"
    assert ui.item("field_text") is field and field.hasActiveFocus()
    assert editor.undoAction["text"] == "Undo Change text of p9b1"

    # an invalid value shows its problem; Esc goes back to the value
    ui.click("field_x")
    ui.key(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    ui.type("-")
    ui.key(Qt.Key.Key_Escape)
    assert ui.item("field_x").property("value") == 10


def test_a_number_applies_as_it_is_typed_esc_goes_back(open_ui):
    ui = open_ui()
    select(ui, 1)
    editor = ui.app.tabs.editor

    # WHEN: a number is typed, without Enter
    ui.click("field_x")
    ui.key(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    ui.type("2")
    assert page_object(editor, 1)["x"] == 2
    ui.type("5")

    # THEN: each keystroke applied (Live preview sends it), as one undo step
    assert page_object(editor, 1)["x"] == 25
    assert editor.undoAction["text"] == "Undo Change x of p9b1"
    assert ui.item("field_x").hasActiveFocus()

    # Esc goes back to the number from before the typing, and leaves nothing to undo of it
    ui.key(Qt.Key.Key_Escape)
    assert page_object(editor, 1)["x"] == 10
    assert ui.item("field_x").property("value") == 10
    assert editor.undoAction["text"] != "Undo Change x of p9b1"

    # typed again and left: it stays
    ui.type("7")
    ui.key(Qt.Key.Key_Tab)
    assert page_object(editor, 1)["x"] == 107


def test_an_empty_number_field_writes_nothing_and_esc_goes_back_to_the_number_after_an_undo(open_ui):
    ui = open_ui()
    select(ui, 1)
    editor = ui.app.tabs.editor

    # WHEN: the number is deleted while typing
    ui.click("field_x")
    ui.key(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    ui.key(Qt.Key.Key_Backspace)

    # THEN: the empty field is no 0 (nor sent to the plate as one)
    assert page_object(editor, 1)["x"] == 10
    assert ui.item("field_x").property("displayText") == ""

    # leaving it shows the number again
    ui.key(Qt.Key.Key_Tab)
    assert ui.item("field_x").property("displayText") == "10"

    # GIVEN: a number typed, undone while the field keeps the focus
    ui.click("field_x")
    ui.key(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    ui.type("25")
    editor.undo()
    ui.settle()
    assert page_object(editor, 1)["x"] == 10

    # WHEN: typed again, then Esc
    ui.key(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    ui.type("44")
    ui.key(Qt.Key.Key_Escape)

    # THEN: back to the number before this typing, not the one before the undo
    assert page_object(editor, 1)["x"] == 10


def test_a_template_with_the_variables_it_can_use(open_ui):
    ui = open_ui()
    select(ui, 1)

    # WHEN: switched to a template
    ui.click(inside(ui, "property/text", "template"))

    # THEN: the field has the focus between the braces
    field = ui.item("template_text")
    ui.wait_until(field.hasActiveFocus)
    assert (field.property("text"), field.property("cursorPosition")) == ("{{  }}", 3)

    # WHEN: typing shows the variables
    ui.type("a")
    suggestions = popup(ui, "suggestions")
    ui.wait_until(lambda: suggestions.property("opened"))
    shot(ui, "properties_completer")
    ui.key(Qt.Key.Key_Return)

    # THEN: a variable was written, the template is applied
    assert not suggestions.property("opened")
    text = field.property("text")
    assert text.startswith("{{ ") and text.endswith(" }}") and text != "{{ a }}"
    assert ui.app.tabs.editor.session.is_template(page_object(ui.app.tabs.editor, 1), "text")


def test_the_color_picker(open_ui):
    ui = open_ui()
    select(ui, 3)
    editor = ui.app.tabs.editor

    # WHEN
    ui.click("swatch_bg_color")
    picker = popup(ui, "colorPicker")
    ui.wait_until(lambda: picker.property("opened"))
    shot(ui, "properties_color_picker")
    ui.key(Qt.Key.Key_Left)

    # THEN: the color follows, written like the one before
    color = editor.session.source_of(page_object(editor, 3))["bg_color"]
    assert color != "#FF0000" and color.startswith("#FF") and color == color.upper()

    # WHEN: Esc
    ui.key(Qt.Key.Key_Escape)

    # THEN: back to the color from before, the focus back on the swatch
    ui.wait_until(lambda: not picker.property("visible"))
    assert editor.session.source_of(page_object(editor, 3))["bg_color"] == "#FF0000"
    assert ui.item("swatch_bg_color").hasActiveFocus()


def test_the_channels_of_the_color_picker_by_keyboard(open_ui):
    ui = open_ui()
    select(ui, 3)
    editor = ui.app.tabs.editor

    def color():
        return editor.session.source_of(page_object(editor, 3))["bg_color"]

    # GIVEN: the picker opened with the keyboard
    ui.focus("swatch_bg_color")
    ui.key(Qt.Key.Key_Space)
    picker = popup(ui, "colorPicker")
    ui.wait_until(lambda: picker.property("opened"))
    assert [ui.text(f"colorPicker_{name}") for name in "ARGB"] == ["255", "255", "0", "0"]

    # WHEN: Tab past the square and the bar to the alpha, typed
    ui.key(Qt.Key.Key_Tab)
    ui.key(Qt.Key.Key_Tab)
    assert ui.item("colorPicker_A").hasActiveFocus()
    ui.type("128")

    # THEN: the color has an alpha now
    assert color() == "#80FF0000"

    # WHEN: green, stepped with the arrow keys
    ui.key(Qt.Key.Key_Tab)
    ui.key(Qt.Key.Key_Tab)
    ui.key(Qt.Key.Key_Up, Qt.KeyboardModifier.ShiftModifier)
    ui.key(Qt.Key.Key_Up)

    # THEN
    assert color() == "#80FF1100"
    assert ui.text("colorPicker_text") == "#80FF1100"

    # WHEN: Enter keeps it
    ui.key(Qt.Key.Key_Return)

    # THEN
    ui.wait_until(lambda: not picker.property("visible"))
    assert color() == "#80FF1100"


def test_the_icon_picker_inserts_an_icon(open_ui):
    ui = open_ui()
    select(ui, 1)
    ui.click("field_text")
    ui.key(Qt.Key.Key_End)

    # WHEN
    button = inside(ui, "property/text", "insertIcon")
    ui.click(button)
    picker = popup(ui, "iconPicker")
    ui.wait_until(lambda: picker.property("opened"))
    ui.type("arrow-down-box")
    shot(ui, "properties_icon_picker")
    ui.key(Qt.Key.Key_Return)

    # THEN: the icon is where the cursor was
    assert page_object(ui.app.tabs.editor, 1)["text"] == "A\ue6c0"


def test_the_name_of_a_property_explains_it(open_ui):
    ui = open_ui()
    select(ui, 1)
    label = inside(ui, "property/text", "name")

    QTest.mouseMove(ui.window, label.mapToScene(QPointF(label.width() - 5, label.height() / 2)).toPoint())

    card = popup(ui, "helpCard")
    ui.wait_until(lambda: card.property("opened"))
    assert ui.text("helpName") == "text"
    shot(ui, "properties_help")

    # the card goes with the object
    select(ui)
    ui.wait_until(lambda: not card.property("visible"))


def test_shift_f1_in_a_field_explains_its_property_and_esc_goes_back_to_the_field(open_ui):
    ui = open_ui()
    select(ui, 1)
    ui.click("field_text")
    card = popup(ui, "helpCard")

    # WHEN
    ui.key(Qt.Key.Key_F1, Qt.KeyboardModifier.ShiftModifier)

    # THEN: the card of the property, with the focus
    ui.wait_until(lambda: card.property("opened"))
    assert ui.text("helpName") == "text"
    assert card.property("activeFocus")

    # WHEN
    ui.key(Qt.Key.Key_Escape)

    # THEN: the field has the focus again, its value as it was
    ui.wait_until(lambda: not card.property("visible"))
    ui.wait_until(ui.item("field_text").hasActiveFocus)
    assert page_object(ui.app.tabs.editor, 1)["text"] == "A"

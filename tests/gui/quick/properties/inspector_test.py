"""
The inspector of the selected objects (`app.properties.inspector`), without a window. Ported from the tests of the widget
window's properties panel (`tests/gui/page_layout_editor/editing_test.py`, `includes_test.py`, `files_test.py`).
"""

from pathlib import Path

import pytest
from PyQt6.QtCore import QCoreApplication

from openhasp_config_manager.gui.quick.window.dialogs import YES
from tests import TestBase
from tests.gui.quick.support.editor_files import DOT_INCLUDE, DOT_JSONL, EDITOR_JSONL
from tests.gui.quick.shared.helpers import page_object


def select(editor, inspector, *ids: int):
    editor.select([page_object(editor, obj_id) for obj_id in ids])
    inspector.refresh()
    return page_object(editor, ids[0]) if ids else None


def rows(inspector, kind: str = "property"):
    """name -> the row, of the rows of a kind"""
    return {row["name"] or row["section"]: row for _key, row in inspector.rows.rows if row["kind"] == kind}


def directive_rows(inspector):
    """`vars.prefix` -> the row of a value of the `!include`"""
    return {f"{row['section']}.{row['name']}": row for _key, row in inspector.rows.rows if row["kind"] == "directive"}


def settle():
    """What the inspector does a turn of the event loop after a change of the draft."""
    for _ in range(3):
        QCoreApplication.processEvents()


class TestProperties(TestBase):
    def test_a_property_has_the_field_of_its_value(self, editor, inspector):
        # WHEN
        select(editor, inspector, 1)

        # THEN
        view = inspector.view
        assert (view["kind"], view["name"], view["type"], view["location"]) == (
            "object",
            "p9b1",
            "label",
            "devices/test_device/editor.jsonl",
        )
        assert (view["canDuplicate"], view["canRemove"], view["canResetAll"]) == (True, True, False)
        properties = rows(inspector)
        assert (properties["x"]["field"], properties["x"]["number"], properties["x"]["suffix"]) == ("number", 10, "px")
        assert (properties["text"]["field"], properties["text"]["text"], properties["text"]["insertIcon"]) == (
            "text",
            "A",
            True,
        )
        assert properties["obj"]["enabled"] is False
        assert [row["title"] for _key, row in inspector.rows.rows if row["kind"] == "group"] == ["Object", "Position", "Text"]

    def test_nothing_or_several_selected(self, editor, inspector):
        # WHEN
        select(editor, inspector)

        # THEN
        assert inspector.view["kind"] == "none"
        assert inspector.view["hint"] == "Select an object on the plate to edit its properties."

        # WHEN
        select(editor, inspector, 1, 2)

        # THEN
        assert inspector.view["kind"] == "multi"
        assert inspector.view["hint"] == "2 objects selected. Select a single object to edit its properties."
        assert (inspector.view["canRemove"], inspector.view["removeText"]) == (True, "Remove Objects")
        assert inspector.rows.count == 0

    def test_without_edit_mode_it_says_how_to_select(self, editor, inspector):
        editor.set_edit_mode(False)
        inspector.refresh()

        assert inspector.view["hint"] == "Turn on Edit (Ctrl+E) to select and change objects."

    def test_an_invalid_value_is_shown_and_not_applied(self, editor, inspector):
        # GIVEN
        obj = select(editor, inspector, 1)

        # WHEN
        inspector.setValue("x", "10 px")

        # THEN
        assert rows(inspector)["x"]["error"] == "Use pixels (e.g. 120) or a percentage of the screen (e.g. 15%)."
        assert obj["x"] == 10
        assert editor.session.is_dirty is False

        # WHEN: a percentage
        inspector.setValue("x", "10%")

        # THEN
        assert rows(inspector)["x"]["error"] == ""
        assert editor.session.source_of(obj)["x"] == "10%"

    def test_pixels_typed_into_the_field_of_a_percentage_keep_the_field(self, editor, inspector):
        # GIVEN: x is a percentage, a text field
        obj = select(editor, inspector, 1)
        inspector.setValue("x", "10%")
        key = next(key for key, row in inspector.rows.rows if row["name"] == "x")

        # WHEN: typing pixels
        inspector.setValue("x", "1")
        inspector.setValue("x", "12")

        # THEN: the field stays the text field that is typed into (the number field would take its place and the focus)
        assert editor.session.source_of(obj)["x"] == 12
        assert (rows(inspector)["x"]["field"], rows(inspector)["x"]["text"]) == ("text", "12")
        assert next(key for key, row in inspector.rows.rows if row["name"] == "x") == key

        # WHEN: an undo goes back to the value from before the typing
        editor.undo()
        settle()

        # THEN: it shows the value of the draft in its own field
        assert (rows(inspector)["x"]["field"], rows(inspector)["x"]["number"]) == ("number", 10)

    def test_the_problem_of_what_was_typed_goes_with_an_undo(self, editor, inspector):
        # GIVEN
        select(editor, inspector, 1)
        inspector.setValue("text", "B")
        inspector.setValue("id", 2)
        assert rows(inspector)["id"]["error"] == "Id 2 is already used on page 9."

        # WHEN
        editor.undo()
        settle()

        # THEN: the field shows the value of the draft, without a problem
        assert page_object(editor, 1)["text"] == "A"
        assert rows(inspector)["id"]["error"] == ""

    def test_an_id_that_another_object_has_is_refused(self, editor, inspector):
        select(editor, inspector, 1)

        inspector.setValue("id", 2)

        assert rows(inspector)["id"]["error"] == "Id 2 is already used on page 9."

    def test_a_choice_writes_the_value_with_its_type(self, editor, inspector):
        # GIVEN
        obj = select(editor, inspector, 1)
        inspector.setValue("mode", "dots")
        row = rows(inspector)["mode"]
        assert row["field"] == "choice"

        # WHEN
        inspector.setChoice("mode", row["choices"].index(next(text for text in row["choices"] if text.startswith("crop"))))

        # THEN
        assert editor.session.source_of(obj)["mode"] == "crop"

    def test_a_color_is_checked_and_shown_in_its_swatch(self, editor, inspector):
        # GIVEN
        obj = select(editor, inspector, 1)

        # WHEN
        inspector.setValue("bg_color", "#00FF00")
        row = rows(inspector)["bg_color"]

        # THEN
        assert (row["field"], row["swatch"]) == ("color", "#ff00ff00")
        assert editor.session.source_of(obj)["bg_color"] == "#00FF00"

        # WHEN
        inspector.setValue("bg_color", "#00FF0")

        # THEN
        assert rows(inspector)["bg_color"]["error"] == "Not a color: use #RRGGBB or a color name."

    def test_a_picked_color_is_written_like_the_one_before(self, inspector):
        assert inspector.colorText("#ff0000", 0, 255, 0, 255) == "#00ff00"
        assert inspector.colorText("#FF0000", 0, 255, 0, 255) == "#00FF00"
        assert inspector.colorText("#80FF0000", 0, 255, 0, 255) == "#FF00FF00"
        assert inspector.colorText("red", 0, 255, 0, 128) == "#8000FF00"
        assert inspector.parseColor("red") == {"valid": True, "red": 255, "green": 0, "blue": 0, "alpha": 255}
        assert inspector.parseColor("nope")["valid"] is False

    def test_the_icons_of_openhasp_are_found_by_name(self, inspector):
        icons = inspector.icons("arrow-down")

        assert {"name": "arrow-down", "char": "\ue045"} in icons
        assert all("arrow-down" in icon["name"] for icon in icons)


class TestLockedPosition(TestBase):
    def _lock(self, editor, obj_id: int):
        obj = page_object(editor, obj_id)
        editor.session.set_source_value(obj, "x", "10%")
        return obj

    def test_use_pixels_is_offered_only_for_a_locked_position_and_makes_it_movable(self, editor, inspector):
        # GIVEN
        obj = self._lock(editor, 2)

        # WHEN
        select(editor, inspector, 1)
        unlocked = inspector.view["locked"]["shown"]
        select(editor, inspector, 2)

        # THEN
        assert unlocked is False
        assert inspector.view["locked"] == {
            "shown": True,
            "text": "x or y is a template or a percentage, so the object can't be dragged.",
        }
        assert editor.is_movable(obj) is False

        # WHEN
        inspector.usePixels()

        # THEN
        assert isinstance(editor.session.source_of(obj)["x"], int)
        assert editor.is_movable(obj) is True
        settle()
        assert inspector.view["locked"]["shown"] is False

    def test_several_locked_objects_are_counted(self, editor, inspector):
        self._lock(editor, 2)

        select(editor, inspector, 1, 2)

        assert (
            inspector.view["locked"]["text"]
            == "1 of 2 objects have a template or a percentage in x or y, so they can't be dragged."
        )


class TestPropertyHelp(TestBase):
    def test_the_name_of_a_property_explains_it(self, editor, inspector):
        select(editor, inspector, 1)

        help = inspector.help("text")

        assert (help["shown"], help["name"], help["issues"]) == (True, "text", [])
        assert help["url"].startswith("https://")

    def test_a_property_that_is_not_in_the_file_says_so(self, editor, inspector):
        select(editor, inspector, 1)

        help = inspector.help("bg_color")

        assert help["issues"] == [
            {
                "severity": "hint",
                "text": "Not in the file: a default of the theme or computed. Changing it writes it to the file.",
            }
        ]
        assert help["name"] == "bg_color"


class TestUndo(TestBase):
    def test_typing_into_a_property_is_one_step_until_another_object_is_selected(self, editor, inspector):
        # GIVEN
        select(editor, inspector, 1)

        # WHEN typing
        for text in ["Ab", "Abc"]:
            inspector.setValue("text", text)
        # and again after another object was selected
        select(editor, inspector, 2)
        select(editor, inspector, 1)
        inspector.setValue("text", "Abcd")

        # THEN
        assert editor.undoAction["text"] == "Undo Change text of p9b1"
        editor.undo()
        assert page_object(editor, 1)["text"] == "Abc"
        editor.undo()
        assert page_object(editor, 1)["text"] == "A"
        assert editor.undoAction["enabled"] is False

    def test_resetting_all_properties_is_one_step(self, editor, inspector):
        # GIVEN
        select(editor, inspector, 1)
        inspector.setValue("text", "B")
        inspector.setValue("x", 50)
        assert inspector.view["canResetAll"] is True
        assert rows(inspector)["x"]["changed"] is True
        assert rows(inspector)["x"]["resetTip"] == "Reset x to 10"

        # WHEN
        inspector.resetAll()

        # THEN
        label = page_object(editor, 1)
        assert (label["text"], label["x"]) == ("A", 10)
        assert editor.session.is_dirty is False
        assert editor.undoAction["text"] == "Undo Reset p9b1"
        editor.undo()
        assert (page_object(editor, 1)["text"], page_object(editor, 1)["x"]) == ("B", 50)

    def test_a_property_that_was_not_in_the_file_is_reset_by_removing_it(self, editor, inspector):
        # GIVEN
        obj = select(editor, inspector, 1)
        inspector.setValue("bg_color", "#00FF00")
        assert rows(inspector)["bg_color"]["resetTip"] == "Reset bg_color to the theme default"

        # WHEN
        inspector.reset("bg_color")

        # THEN
        assert "bg_color" not in editor.session.source_of(obj)
        assert editor.undoAction["text"] == "Undo Reset bg_color of p9b1"

    def test_typing_keeps_the_rows_and_a_move_shows_the_new_value(self, editor, inspector):
        # GIVEN
        select(editor, inspector, 1)
        keys = inspector.rows.keys()

        # WHEN typing
        inspector.setValue("text", "Ab")
        settle()

        # THEN the fields stay, the preview shows the text
        assert inspector.rows.keys() == keys
        assert page_object(editor, 1)["text"] == "Ab"

        # WHEN the object is moved in the preview
        editor.objects.nudge_selected(1, 0)
        settle()

        # THEN the inspector shows the new x (and y, which a move writes), the other fields stay
        assert rows(inspector)["x"]["number"] == 11
        assert set(keys) < set(inspector.rows.keys())


class TestTemplates(TestBase):
    def test_a_template_starts_with_its_braces_and_the_cursor_between_them(self, editor, inspector):
        # GIVEN
        obj = select(editor, inspector, 1)

        # WHEN
        inspector.setTemplateMode("text", True)

        # THEN nothing is checked or written yet; the field takes the focus between the braces
        row = rows(inspector)["text"]
        assert (row["field"], row["text"], row["templateMode"]) == ("template", "{{  }}", True)
        assert inspector.takeFocus(next(key for key, value in inspector.rows.rows if value is row)) == 3
        assert editor.session.is_template(obj, "text") is False
        assert obj["text"] == "A"

    def test_typing_into_the_braces_makes_a_template(self, editor, inspector):
        # GIVEN
        obj = select(editor, inspector, 1)
        inspector.setTemplateMode("text", True)

        # WHEN
        inspector.setTemplate("text", "{{ 1 + 1 }}")

        # THEN
        assert editor.session.is_template(obj, "text") is True
        assert rows(inspector)["text"]["valueHint"] == "= '2'"

    def test_a_template_that_is_not_valid_yet_survives_a_change_of_the_draft(self, editor, inspector):
        # GIVEN
        obj = select(editor, inspector, 1)
        inspector.setTemplateMode("text", True)
        inspector.setTemplate("text", "{{ nope")
        assert rows(inspector)["text"]["error"] != ""

        # WHEN: e.g. the object was moved
        editor.objects.nudge_selected(1, 0)
        settle()

        # THEN
        assert rows(inspector)["text"]["text"] == "{{ nope"
        assert editor.session.is_template(obj, "text") is False

        # WHEN: Esc
        inspector.revertField("text")

        # THEN
        assert (rows(inspector)["text"]["field"], rows(inspector)["text"]["error"]) == ("text", "")

    def test_a_template_turned_off_keeps_its_value(self, editor, inspector):
        # GIVEN
        obj = select(editor, inspector, 1)
        inspector.setTemplateMode("text", True)
        inspector.setTemplate("text", "{{ 1 + 1 }}")

        # WHEN
        inspector.setTemplateMode("text", False)

        # THEN
        assert editor.session.source_of(obj)["text"] == "2"
        assert rows(inspector)["text"]["field"] == "text"

    def test_the_variables_are_suggested_and_written_at_the_cursor(self, editor, inspector):
        # GIVEN
        select(editor, inspector, 1)
        variables = [row["template"] for row in inspector.suggest("", "", 0)["rows"]]
        assert variables, "the test device has variables"
        variable = variables[0]
        name = variable[3:-3]

        # WHEN: the start of a name, inside of a template
        typed = "{{ " + name[:3]
        found = inspector.suggest("", typed, len(typed))["rows"]

        # THEN the matched characters are marked
        assert found[0]["template"].startswith("{{ " + name[:3]) or any(row["template"] == variable for row in found)
        assert "".join(part["text"] for part in found[0]["parts"]) == found[0]["template"]
        assert any(part["matched"] for part in found[0]["parts"])

        # WHEN chosen
        done = inspector.complete(typed, len(typed), variable)

        # THEN the template is closed
        assert done == {"text": variable, "cursor": len("{{ " + name)}

    def test_a_word_outside_of_a_template_becomes_one_but_a_text_suggests_nothing(self, editor, inspector):
        select(editor, inspector, 1)
        variable = inspector.suggest("", "", 0)["rows"][0]["template"]

        assert inspector.complete("x", 1, variable) == {"text": variable, "cursor": len(variable)}
        assert inspector.suggest("", "Hello ", 6)["rows"] == []


class TestRemoving(TestBase):
    def test_removing_the_selected_objects_shows_nothing(self, editor, inspector, dialogs_yes):
        # GIVEN
        select(editor, inspector, 1, 2)

        # WHEN (in the widget window this crashed once: the selection of removed objects was reported)
        inspector.remove()
        settle()

        # THEN
        assert inspector.view["kind"] == "none"
        assert inspector.objects == []
        assert [obj.get("id") for obj in editor.page_objects if obj.get("page") == 9] == []

    def test_duplicate_selects_the_copy(self, editor, inspector):
        select(editor, inspector, 1)

        inspector.duplicate()
        settle()

        assert inspector.view["name"] == "p9b3"


@pytest.fixture
def dialogs_yes(app):
    app.asker.answers.append(YES)


class TestIncludedObjects(TestBase):
    @pytest.fixture
    def editor_files(self):
        return {
            "common/parts/dot.jsonl": DOT_JSONL,
            "devices/test_device/editor.jsonl": EDITOR_JSONL + DOT_INCLUDE,
        }

    def test_the_properties_are_read_only_and_lead_to_the_part_and_the_directive(
        self, app, editor, inspector, cfg, monkeypatch
    ):
        # GIVEN
        revealed = []
        monkeypatch.setattr(app.shell, "reveal", lambda path, line: revealed.append((Path(path), line)))
        requested = []
        editor.editPartRequested.connect(lambda part, instance: requested.append(part))

        # WHEN
        select(editor, inspector, 21)
        inspector.openPart()
        inspector.openInclude()
        inspector.editPart()

        # THEN
        assert revealed == [(cfg / "common/parts/dot.jsonl", 1), (cfg / "devices/test_device/editor.jsonl", 4)]
        assert requested == [(cfg / "common/parts/dot.jsonl").resolve()]
        view = inspector.view
        assert (view["location"], view["badge"], view["readOnly"]["shown"]) == ("common/parts/dot.jsonl:1", "included", True)
        assert view["readOnly"]["text"].startswith("It is included from common/parts/dot.jsonl:1")
        assert (view["canRemove"], view["canDuplicate"]) == (False, False)
        # only the vars and for of the !include can be changed
        assert {name: row["text"] for name, row in directive_rows(inspector).items()} == {
            "vars.prefix": "",
            "for.id": "[20, 21]",
        }
        assert directive_rows(inspector)["for.id"]["valueHint"] == "This instance: 21"
        [instance] = [row for _key, row in inspector.rows.rows if row["kind"] == "instance"]
        assert (instance["text"], instance["badge"]) == ("The !include at devices/test_device/editor.jsonl:4", "")
        assert rows(inspector, "value")["x"]["text"] == "210"
        assert rows(inspector, "value")["x"]["tip"] == "In the part: {{ id * 10 }}"
        assert rows(inspector) == {}

    def test_a_var_edit_renders_the_instances_again_and_keeps_the_rows(self, editor, inspector):
        # GIVEN
        obj = select(editor, inspector, 21)
        keys = inspector.rows.keys()

        # WHEN
        inspector.setDirective("vars", "prefix", "#", 1)
        settle()

        # THEN
        assert (page_object(editor, 20)["text"], obj["text"]) == ("#20", "#21")
        assert inspector.rows.keys() == keys
        assert rows(inspector, "value")["text"]["text"] == "#21"
        assert editor.session.is_dirty is True
        assert editor.undoAction["text"] == "Undo Change vars.prefix of the !include"

        # WHEN: typing on is the same step
        inspector.setDirective("vars", "prefix", "#:", 2)
        editor.undo()

        # THEN
        assert page_object(editor, 21)["text"] == "21"

    def test_a_for_edit_adds_instances_and_keeps_the_selection_and_the_field(self, editor, inspector):
        # GIVEN
        obj = select(editor, inspector, 21)
        keys = inspector.rows.keys()

        # WHEN
        inspector.setDirective("for", "id", "[20, 21, 22]", 12)
        settle()

        # THEN
        assert page_object(editor, 22)["x"] == 220
        assert editor.selected == [obj]
        assert directive_rows(inspector)["for.id"]["text"] == "[20, 21, 22]"
        assert inspector.rows.keys() == keys
        # the field keeps the focus where it was, also if it was made again
        assert inspector.takeFocus(next(key for key in keys if key.endswith("/directive/for/id"))) == 12

        # WHEN: JSON written another way
        inspector.setDirective("for", "id", "[20,21,22]", 10)
        settle()

        # THEN: the field keeps what was typed, it means the same
        assert directive_rows(inspector)["for.id"]["text"] == "[20,21,22]"

    def test_an_invalid_value_is_shown_and_not_applied(self, editor, inspector):
        # GIVEN
        select(editor, inspector, 21)

        # WHEN: not JSON yet
        inspector.setDirective("for", "id", "[20,", 4)

        # THEN
        assert (
            directive_rows(inspector)["for.id"]["error"] == "Write a JSON list of values, e.g. [1, 2, 3], or use a template."
        )

        # WHEN: an id that another object has
        inspector.setDirective("for", "id", "[1, 21]", 7)

        # THEN
        assert directive_rows(inspector)["for.id"]["error"].startswith(
            "p9b1 of common/parts/dot.jsonl:1 (id=1) is also the id of"
        )
        assert editor.session.is_dirty is False
        assert [obj.get("id") for obj in editor.page_objects if obj.get("page") == 9] == [1, 2, 20, 21]

    def test_a_template_value(self, editor, inspector):
        # GIVEN
        select(editor, inspector, 21)

        # WHEN
        inspector.setDirectiveTemplateMode("for", "id", True)
        assert directive_rows(inspector)["for.id"]["text"] == "{{  }}"
        inspector.setDirective("for", "id", "{{ range(21, 24) }}", 19)

        # THEN
        assert {21, 22, 23} <= {obj.get("id") for obj in editor.page_objects}
        assert editor.session.source_of(page_object(editor, 21))["text"] == "{{ prefix }}{{ id }}"

        # WHEN: back to a value
        inspector.setDirectiveTemplateMode("for", "id", False)

        # THEN the instances stay
        assert editor.session.directive_of(page_object(editor, 21))["for"] == {"id": [21, 22, 23]}

    def test_a_name_is_added_to_the_vars_and_undo_removes_it(self, editor, inspector):
        # GIVEN
        select(editor, inspector, 21)

        # WHEN
        added = inspector.addDirective("vars", "unit", "°C")

        # THEN: a text, and a field for it
        assert added is True
        assert editor.session.directive_of(page_object(editor, 21))["vars"] == {"prefix": "", "unit": "°C"}
        settle()
        assert directive_rows(inspector)["vars.unit"]["text"] == "°C"
        assert editor.undoAction["text"] == "Undo Add vars.unit to the !include"

        # WHEN: JSON is a value
        inspector.addDirective("vars", "size", "12")

        # THEN
        assert editor.session.directive_of(page_object(editor, 21))["vars"]["size"] == 12

        # WHEN
        editor.undo()
        editor.undo()
        settle()

        # THEN
        assert editor.session.directive_of(page_object(editor, 21))["vars"] == {"prefix": ""}
        assert "vars.unit" not in directive_rows(inspector)
        assert editor.session.is_dirty is False

    @pytest.mark.parametrize(
        "key, name, value, error",
        [
            ("vars", "", "1", "Enter a name."),
            ("vars", "2nd", "1", "2nd is not a name that templates can use"),
            ("vars", "a.b", "1", "a.b is not a name that templates can use"),
            ("vars", "for", "1", "for is not a name that templates can use"),
            ("vars", "b4", "1", "b4 is the name of an object in the templates."),
            ("vars", "prefix", "1", "prefix is already in vars."),
            ("for", "id", "[1]", "id is already in for."),
            ("for", "prefix", "[1]", "prefix is already in vars."),
            ("for", "row", "3", "Write a JSON list of values"),
            ("for", "row", "", "Write a JSON list of values"),
        ],
    )
    def test_an_invalid_name_is_shown_and_not_added(self, editor, inspector, key, name, value, error):
        # GIVEN
        select(editor, inspector, 21)

        # WHEN
        added = inspector.addDirective(key, name, value)

        # THEN
        assert added is False
        assert rows(inspector, "section")[key]["error"].startswith(error)
        assert editor.session.is_dirty is False

    def test_a_loop_variable_is_added_and_the_object_stays_selected(self, editor, inspector):
        # GIVEN
        select(editor, inspector, 21)

        # WHEN
        inspector.addDirective("for", "row", "[0]")
        settle()

        # THEN: the instances are new, the one of the same id is selected
        obj = page_object(editor, 21)
        assert editor.session.origin_of(obj).includes[0].loop == {"id": 21, "row": 0}
        assert editor.selected == [obj]
        assert directive_rows(inspector)["for.row"]["text"] == "[0]"

    def test_removing_the_last_var_removes_the_vars_from_the_directive(self, editor, inspector):
        # GIVEN
        select(editor, inspector, 21)

        # WHEN
        inspector.removeDirective("vars", "prefix")
        settle()

        # THEN: the part has no prefix anymore, it stays as written
        assert "vars" not in editor.session.directive_of(page_object(editor, 21))
        assert "vars.prefix" not in directive_rows(inspector)
        assert rows(inspector, "section")["vars"]["text"] == "No vars: the part has the variables of the file."
        assert editor.undoAction["text"] == "Undo Remove vars.prefix from the !include"

        # WHEN
        editor.undo()

        # THEN
        assert editor.session.directive_of(page_object(editor, 21))["vars"] == {"prefix": ""}

    def test_removing_a_name_that_the_part_needs_is_shown_and_not_applied(self, editor, inspector):
        select(editor, inspector, 21)

        # WHEN: the ids come from the loop
        inspector.removeDirective("for", "id")

        # THEN
        assert rows(inspector, "section")["for"]["error"] != ""
        assert editor.session.is_dirty is False


class TestNestedVars(TestBase):
    @pytest.fixture
    def editor_files(self):
        return {
            "common/parts/bar.jsonl": '{"page": 9, "id": "{{ bar.id }}", "obj": "label", "text": "{{ bar.text }}"}\n',
            "devices/test_device/editor.jsonl": EDITOR_JSONL
            + '{"!include": "common/parts/bar.jsonl", "vars": {"bar": {"id": 30, "text": "2:35"}}}\n',
        }

    def test_a_var_that_is_a_mapping_has_a_field_for_each_value(self, editor, inspector):
        # GIVEN
        obj = select(editor, inspector, 30)
        assert {name: row["text"] for name, row in directive_rows(inspector).items()} == {
            "vars.bar.id": "30",
            "vars.bar.text": "2:35",
        }

        # WHEN: the text stays a text, also when it looks like a number
        inspector.setDirective("vars", "bar.text", "12", 2)

        # THEN
        assert obj["text"] == "12"
        assert editor.session.directive_of(obj)["vars"] == {"bar": {"id": 30, "text": "12"}}

        # WHEN: the id is JSON
        inspector.setDirective("vars", "bar.id", "31", 2)

        # THEN
        assert editor.session.directive_of(page_object(editor, 31))["vars"] == {"bar": {"id": 31, "text": "12"}}

    def test_a_value_inside_of_a_mapping_is_removed(self, editor, inspector):
        select(editor, inspector, 30)

        inspector.removeDirective("vars", "bar.text")

        assert editor.session.directive_of(page_object(editor, 30))["vars"] == {"bar": {"id": 30}}


class TestSharedInclude(TestBase):
    @pytest.fixture
    def editor_files(self):
        return {"common/parts/dot.jsonl": DOT_JSONL, "common/editor.jsonl": EDITOR_JSONL + DOT_INCLUDE}

    @pytest.fixture
    def boot_cmd(self):
        return "run L:/common_editor.jsonl\n"

    def test_a_directive_in_the_common_folder_is_marked_as_shared(self, editor, inspector):
        select(editor, inspector, 20)

        [instance] = [row for _key, row in inspector.rows.rows if row["kind"] == "instance"]
        assert instance["badge"] == "shared"
        assert instance["valueHint"] == (
            "The !include is in a shared file: saving a change changes the pages of every device that loads it."
        )

    def test_an_object_of_a_shared_file_is_marked_as_shared(self, editor, inspector):
        select(editor, inspector, 1)

        assert inspector.view["badge"] == "shared"


class TestPartMode(TestBase):
    @pytest.fixture
    def editor_files(self):
        return {
            "common/parts/dot.jsonl": DOT_JSONL,
            "devices/test_device/editor.jsonl": EDITOR_JSONL + DOT_INCLUDE,
        }

    def test_in_part_mode_the_object_of_the_instance_is_edited_and_every_instance_follows(self, app, editor, inspector):
        # GIVEN: "Edit the part" of p9b21: its part tab is the active one
        select(editor, inspector, 21)
        inspector.editPart()
        editor = app.tabs.editor
        assert editor.part_focus is not None

        # WHEN
        select(editor, inspector, 21)

        # THEN: its properties can be changed, the template as written; the !include is not the part's
        assert inspector.view["readOnly"]["shown"] is False
        assert (rows(inspector)["text"]["field"], rows(inspector)["text"]["text"]) == ("template", "{{ prefix }}{{ id }}")
        assert directive_rows(inspector) == {}

        # WHEN
        inspector.setTemplate("text", "-{{ id }}")

        # THEN
        assert (page_object(editor, 20)["text"], page_object(editor, 21)["text"]) == ("-20", "-21")
        assert editor.undoAction["text"] == "Undo Change text of p9b21"


class TestEditMenu(TestBase):
    def test_the_edit_menu_acts_on_the_selection_while_the_view_has_the_focus(self, app, editor, inspector):
        properties = app.properties
        assert "remove" not in properties.editable

        select(editor, inspector, 1)
        assert properties.editable == ["copy", "paste", "duplicate", "remove"]

        properties.edit("duplicate")
        assert [obj.get("id") for obj in editor.page_objects if obj.get("page") == 9] == [1, 2, 3]

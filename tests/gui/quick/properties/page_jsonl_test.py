"""
The Page JSONL (`app.properties.pageJsonl`), without a window. Ported from the tests of the widget window's
`jsonl_preview.py` (`tests/gui/page_layout_editor/files_test.py`, `view_test.py`, `source_editor_window_test.py`).
"""

import orjson
from PyQt6.QtGui import QGuiApplication

from tests import TestBase
from tests.gui.quick.shared.helpers import component_key, page_object


def ids_of(jsonl, lines):
    return {orjson.loads(jsonl.lines[line])["id"] for line in lines}


class TestPageJsonl(TestBase):
    def test_the_objects_of_the_page_one_line_each_in_their_order(self, app, editor):
        jsonl = app.properties.pageJsonl

        assert jsonl.lines == ['{"page":9,"id":1,"obj":"label","text":"A","x":10}', '{"page":9,"id":2,"obj":"btn","text":"B"}']
        assert jsonl.placeholder == ""
        assert jsonl.columns == len(jsonl.lines[0])
        [first, _second] = [row["html"] for _key, row in jsonl.rows.rows]
        assert first.startswith('<span style="color: ')

        # WHEN: another page
        editor.go_to_page(1)

        # THEN
        assert 50 in [orjson.loads(line)["id"] for line in jsonl.lines]
        assert all(orjson.loads(line)["page"] in (0, 1) for line in jsonl.lines)

    def test_selecting_an_object_marks_its_line_and_dims_the_other_files(self, app, editor):
        # GIVEN: an object of another file on page 9
        jsonl = app.properties.pageJsonl
        other = editor.session.add_object(
            component_key(editor, "page.jsonl"), {"page": 9, "id": 60, "obj": "label", "text": "other", "x": 0, "y": 0}
        )
        editor.go_to_page(9)

        # WHEN
        editor.select([page_object(editor, 1)])

        # THEN
        assert ids_of(jsonl, jsonl.selected_lines) == {1}
        assert jsonl.firstSelected == jsonl.selected_lines[0]
        assert ids_of(jsonl, jsonl.dimmed_lines) == {60}

        # WHEN
        editor.select([other])

        # THEN
        assert ids_of(jsonl, jsonl.dimmed_lines) == {1, 2}

        # WHEN
        editor.select([])

        # THEN
        assert (jsonl.dimmed_lines, jsonl.selected_lines, jsonl.firstSelected) == ([], [], -1)

    def test_the_jsonl_dims_the_objects_of_other_files_than_the_highlighted_one(self, app, editor):
        # GIVEN: the objects of page 9 are all in editor.jsonl
        jsonl = app.properties.pageJsonl

        # WHEN
        editor.highlight_component(component_key(editor, "page.jsonl"))
        other_file = ids_of(jsonl, jsonl.dimmed_lines)
        editor.highlight_component(component_key(editor, "editor.jsonl"))
        same_file = ids_of(jsonl, jsonl.dimmed_lines)
        editor.highlight_component(None)

        # THEN
        assert other_file == {1, 2}
        assert same_file == set()
        assert jsonl.dimmed_lines == []

    def test_removed_objects_leave_the_lines(self, app, editor):
        # GIVEN
        jsonl = app.properties.pageJsonl
        app.asker.answers.append("yes")
        editor.select([page_object(editor, 1), page_object(editor, 2)])

        # WHEN
        editor.objects.remove_selected()

        # THEN
        assert (jsonl.lines, jsonl.placeholder) == ([], "No objects on this page.")

    def test_copy_puts_the_lines_on_the_clipboard(self, app):
        app.commands.trigger("page_jsonl.copy")

        assert QGuiApplication.clipboard().text() == "\n".join(app.properties.pageJsonl.lines)

    def test_objects_that_share_an_id_are_both_shown(self, app, editor):
        editor.session.add_object(component_key(editor, "editor.jsonl"), {"page": 9, "id": 2, "y": 5})

        assert [orjson.loads(line)["id"] for line in app.properties.pageJsonl.lines] == [1, 2, 2]

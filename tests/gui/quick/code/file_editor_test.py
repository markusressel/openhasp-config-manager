"""
The editor of one file of the Code view (`FileEditor`), on a document without a window: what the widget editor's tests
check (`tests/gui/code_editor/`), through the new editor. The text it shows is a projection of the file (folds).
"""

from PyQt6.QtCore import Qt

from openhasp_config_manager.gui.domain.problems import Severity
from openhasp_config_manager.gui.domain.source.issues import SourceIssue
from openhasp_config_manager.gui.domain.source.search import SearchQuery
from openhasp_config_manager.gui.domain.source.syntax import Language
from tests.gui.quick.code.helpers import ALT, CTRL, SHIFT, make_editor

MULTILINE = '{\n  "page": 1,\n  "id": 1,\n  "text": "a"\n}\n{"page": 1, "id": 2, "parentid": 1}\n'
K = Qt.Key


def _completion(typist):
    return typist.editor.completion


class TestText:
    def test_set_text_is_no_edit(self, qapp):
        typist = make_editor("")
        edits = []
        typist.editor.edited.connect(lambda: edits.append(1))
        typist.editor.set_text('{"a": 1}\n{"b": 2}')
        assert edits == []
        typist.type("x")
        assert edits

    def test_set_text_keeps_the_cursor(self, qapp):
        typist = make_editor("one\ntwo\nthree")
        typist.editor.go_to(2, 2)
        typist.editor.set_text("one\ntwo!\nthree")
        assert typist.editor.cursor_line_column == (2, 3)
        typist.editor.set_text("one")
        assert typist.editor.cursor_line_column[0] == 1

    def test_go_to_beyond_the_end_goes_to_the_last_line(self, qapp):
        typist = make_editor("a\nb")
        typist.editor.go_to(99)
        assert typist.editor.cursor_line_column[0] == 2

    def test_issues_are_found_and_marked(self, qapp):
        typist = make_editor('{"page": }')
        assert [(m.line, m.severity) for m in typist.editor.issues] == [(1, Severity.ERROR)]
        assert [row["severity"] for row in typist.editor.gutter] == ["error"]
        typist.editor.set_app_markers([SourceIssue(1, 0, 1, Severity.WARNING, "outside")])
        assert {mark["kind"] for mark in typist.editor.marks} >= {"error", "warning"}
        typist.editor.set_text('{"page": 1}')
        assert typist.editor.issues == []

    def test_issues_are_updated_after_typing(self, qapp):
        typist = make_editor("")
        issues = []
        typist.editor.issuesChanged.connect(lambda: issues.append(1))
        typist.type('{"a":')
        typist.editor.update_issues()
        assert issues and [m.line for m in typist.editor.issues] == [1]
        assert typist.editor.buffer.text == '{"a":}'


class TestTyping:
    def test_brackets_and_quotes_are_closed(self, qapp):
        typist = make_editor("")
        typist.type('{"a')
        assert typist.text == '{"a"}'

    def test_closing_character_is_typed_over(self, qapp):
        typist = make_editor("")
        typist.type('{"a"}')
        assert typist.text == '{"a"}'

    def test_backspace_removes_the_pair(self, qapp):
        typist = make_editor("")
        typist.type("[")
        typist.key(K.Key_Backspace)
        assert typist.text == ""

    def test_no_pair_in_front_of_a_word(self, qapp):
        typist = make_editor("word")
        typist.type("{")
        assert typist.text == "{word"

    def test_selection_is_wrapped(self, qapp):
        typist = make_editor("abc").at(3, anchor=0)
        typist.type('"')
        assert typist.text == '"abc"'

    def test_enter_keeps_the_indentation(self, qapp):
        typist = make_editor("  a").at(3)
        typist.key(K.Key_Return)
        assert typist.text == "  a\n  "

    def test_enter_between_brackets_opens_a_block(self, qapp):
        typist = make_editor("")
        typist.type("{")
        typist.key(K.Key_Return)
        assert typist.text == "{\n  \n}"
        assert typist.editor.cursor_line_column == (2, 3)

    def test_tab_and_backtab(self, qapp):
        typist = make_editor("a").at(1)
        typist.key(K.Key_Tab)
        assert typist.text == "a "
        typist = make_editor("a\n\nb").at(4, anchor=0)
        typist.key(K.Key_Tab)
        assert typist.text == "  a\n\n  b"
        typist.key(K.Key_Backtab)
        assert typist.text == "a\n\nb"

    def test_comment_and_duplicate(self, qapp):
        typist = make_editor('{"a": 1}\n{"b": 2}')
        typist.key(K.Key_Slash, CTRL)
        assert typist.text == '// {"a": 1}\n{"b": 2}'
        typist.key(K.Key_Slash, CTRL)
        assert typist.text == '{"a": 1}\n{"b": 2}'
        typist.key(K.Key_D, CTRL)
        assert typist.text == '{"a": 1}\n{"a": 1}\n{"b": 2}'

    def test_shortcuts_emit_signals(self, qapp):
        typist = make_editor("")
        events = []
        typist.editor.saveRequested.connect(lambda: events.append("save"))
        typist.editor.findRequested.connect(lambda: events.append("find"))
        typist.editor.renameRequested.connect(lambda: events.append("rename"))
        typist.key(K.Key_S, CTRL)
        typist.key(K.Key_F, CTRL)
        typist.key(K.Key_F6, SHIFT)
        assert events == ["save", "find", "rename"]

    def test_undo_and_redo_are_the_editors_own(self, qapp):
        typist = make_editor("")
        typist.type("ab")
        typist.key(K.Key_Return)
        typist.type("c")
        typist.key(K.Key_Z, CTRL)
        assert typist.text == "ab\n"
        typist.key(K.Key_Z, CTRL)
        typist.key(K.Key_Z, CTRL)
        assert typist.text == ""
        typist.key(K.Key_Z, CTRL | SHIFT)
        assert typist.text == "ab"
        assert typist.view_text == "ab"


class TestCompletion:
    def test_property_names(self, qapp):
        typist = make_editor("")
        typist.type('{"bg_c')
        assert _completion(typist)["shown"] and _completion(typist)["words"] == ["bg_color"]
        typist.key(K.Key_Return)
        assert typist.text.startswith('{"bg_color')
        assert not _completion(typist)["shown"]

    def test_a_key_is_completed_before_its_quote(self, qapp):
        typist = make_editor('{\n  "obj": "slider",\n  ').at(len('{\n  "obj": "slider",\n  '))
        typist.type("va")
        assert "val" in _completion(typist)["words"]
        typist.editor.chooseCompletion(_completion(typist)["words"].index("val"))
        assert typist.text.endswith('  "val": ')
        assert typist.editor.cursor_line_column == (3, len('  "val": ') + 1)

    def test_the_quote_that_was_closed_for_us_is_not_doubled(self, qapp):
        typist = make_editor("")
        typist.type('{"alig')
        assert typist.text == '{"alig"}'
        typist.key(K.Key_Return)
        assert typist.text == '{"align": ""}'
        typist.key(K.Key_Escape)
        typist.type("left")
        assert typist.text == '{"align": "left"}'

    def test_the_values_of_a_property(self, qapp):
        typist = make_editor('{"obj": "label", "mode": "').at(26)
        typist.type("d")
        assert _completion(typist)["words"][_completion(typist)["current"]] == "dots"
        typist.key(K.Key_Return)
        assert typist.text == '{"obj": "label", "mode": "dots"'

    def test_the_list_is_moved_with_the_keys_and_explained(self, qapp):
        typist = make_editor('{"obj": "slider", "m').at(20)
        typist.key(K.Key_Space, CTRL)
        first = _completion(typist)["help"]["name"]
        assert _completion(typist)["help"]["shown"]
        typist.key(K.Key_Down)
        assert _completion(typist)["current"] == 1
        assert _completion(typist)["help"]["name"] != first
        typist.key(K.Key_Escape)
        assert not _completion(typist)["shown"]

    def test_variables(self, qapp):
        typist = make_editor('{"text": "{{ ').at(13)
        typist.editor.sources.variables = lambda: ["theme.navbar.height", "theme.name", "other"]
        typist.key(K.Key_Space, CTRL)
        assert len(_completion(typist)["words"]) == 3
        assert not _completion(typist)["help"]["shown"]
        typist.type("the")
        assert len(_completion(typist)["words"]) == 2

    def test_a_chosen_variable_replaces_the_name_at_the_cursor_and_keeps_the_text(self, qapp):
        typist = make_editor('{"text": "Hi {{ th }} you"}').at(18)
        typist.editor.sources.variables = lambda: ["theme.name", "other"]
        typist.key(K.Key_Space, CTRL)
        typist.key(K.Key_Return)
        assert typist.text == '{"text": "Hi {{ theme.name }} you"}'
        assert typist.editor.cursor_line_column[1] == len('{"text": "Hi {{ theme.name') + 1

    def test_only_the_properties_of_the_type_of_the_object(self, qapp):
        typist = make_editor('{"obj": "slider", "page": 1,\n "').at(len('{"obj": "slider", "page": 1,\n "'))
        typist.key(K.Key_Space, CTRL)
        words = set(_completion(typist)["words"])
        assert {"val", "min", "bg_color"} <= words
        assert not {"text", "options", "obj", "page"} & words

    def test_placeholders_in_a_text(self, qapp):
        typist = make_editor("")
        typist.type('{"obj": "label", "text": "%')
        assert len(_completion(typist)["words"]) == 6
        typist.type("ho")
        assert _completion(typist)["words"] == ["%hostname%"]
        typist.key(K.Key_Return)
        assert typist.text == '{"obj": "label", "text": "%hostname%"}'

    def test_nothing_to_complete(self, qapp):
        typist = make_editor("")
        typist.type("zzz")
        assert not _completion(typist)["shown"]
        typist.type('{"w": "%')
        assert not _completion(typist)["shown"]


class TestSearch:
    def test_find_next_wraps(self, qapp):
        typist = make_editor("ab AB ab")
        assert typist.editor.set_search(SearchQuery("ab"))
        starts = []
        for _ in range(4):
            typist.editor.find_next()
            starts.append(min(typist.editor.selection))
        assert starts == [0, 3, 6, 0]
        typist.editor.find_next(forward=False)
        assert min(typist.editor.selection) == 6
        assert len([m for m in typist.editor.marks if m["kind"] == "match"]) == 3

    def test_options_and_no_match(self, qapp):
        typist = make_editor("ab AB abc")
        typist.editor.set_search(SearchQuery("ab", case_sensitive=True))
        assert len(typist.editor.search_matches()) == 2
        typist.editor.set_search(SearchQuery("ab", whole_word=True))
        assert len(typist.editor.search_matches()) == 2
        typist.editor.set_search(SearchQuery("a.", regex=True))
        assert len(typist.editor.search_matches()) == 3
        assert not typist.editor.set_search(SearchQuery("(", regex=True))
        assert not typist.editor.find_next()
        typist.editor.set_search(SearchQuery("zzz"))
        assert not typist.editor.find_next()

    def test_replace(self, qapp):
        typist = make_editor("a1 a2 a3")
        typist.editor.set_search(SearchQuery(r"a(\d)", regex=True))
        typist.editor.find_next()
        assert typist.editor.replace_current(r"b\1\1")
        assert typist.text == "b11 a2 a3"
        assert typist.editor.replace_all("x") == 2
        assert typist.text == "b11 x x"
        assert not typist.editor.replace_current("y")
        typist.key(K.Key_Z, CTRL)
        assert typist.text == "b11 a2 a3"


class TestFolding:
    def test_fold_shows_a_placeholder_and_keeps_the_file(self, qapp):
        typist = make_editor(MULTILINE)
        assert typist.editor.fold_starts() == [1]

        assert typist.editor.fold(1)

        assert typist.view_text.startswith("{ … }\n")
        assert typist.text == MULTILINE
        assert [row["fold"] for row in typist.editor.gutter][:2] == ["folded", ""]
        assert typist.editor.unfold(1)
        assert typist.view_text == MULTILINE
        assert not typist.editor.fold(6)

    def test_toggle_and_all(self, qapp):
        typist = make_editor(MULTILINE + MULTILINE)
        typist.editor.foldAll()
        assert typist.editor.is_folded(1) and typist.editor.is_folded(7)
        typist.editor.unfoldAll()
        assert not typist.editor.is_folded(1)
        assert typist.editor.toggleFold(7)
        assert typist.editor.is_folded(7)

    def test_keys(self, qapp):
        typist = make_editor(MULTILINE)
        typist.editor.go_to(2, 0)
        typist.key(K.Key_Minus, CTRL)
        assert typist.editor.is_folded(1)
        typist.key(K.Key_Equal, CTRL)
        assert not typist.editor.is_folded(1)
        typist.key(K.Key_Underscore, CTRL)
        assert typist.editor.is_folded(1)
        typist.key(K.Key_Plus, CTRL | ALT)
        assert not typist.editor.is_folded(1)

    def test_going_into_a_fold_opens_it(self, qapp):
        typist = make_editor(MULTILINE)
        typist.editor.fold(1)
        typist.editor.go_to(3, 0)
        assert not typist.editor.is_folded(1)

    def test_editing_the_lines_of_a_fold_unfolds_it(self, qapp):
        typist = make_editor(MULTILINE)
        typist.editor.fold(1)
        typist.at(1)
        typist.key(K.Key_Return)
        assert not typist.editor.is_folded(1)
        assert typist.text.count("\n") == MULTILINE.count("\n") + 1
        assert typist.view_text == typist.text

    def test_copy_of_a_fold_is_the_text_of_the_file(self, qapp):
        from PyQt6.QtGui import QGuiApplication

        typist = make_editor(MULTILINE)
        typist.editor.fold(1)
        typist.editor.set_selection(0, MULTILINE.index("}") + 1)
        typist.editor.copy()
        assert QGuiApplication.clipboard().text() == MULTILINE[: MULTILINE.index("}") + 1]

    def test_a_fold_over_the_cursor_puts_it_before_the_placeholder(self, qapp):
        typist = make_editor(MULTILINE)
        typist.at(typist.editor.position_of(3, 2))
        typist.editor.toggleFold(1)
        assert typist.editor.is_folded(1)
        assert typist.editor.cursor_line_column[0] == 1
        assert typist.view.selection()[1] == typist.view_text.index("…") - 1

    def test_the_selection_clipboard_gets_the_text_of_the_file(self, qapp):
        # GIVEN: the mouse selected across a fold (the item puts the view's text, with the "…", on the selection clipboard)
        typist = make_editor(MULTILINE)
        typist.editor.fold(1)
        assert typist.editor.selection_clipboard_text() is None
        typist._move(0, len(typist.view_text))
        assert "…" in typist.view_text

        # THEN: the file's text goes there instead
        assert typist.editor.selection_clipboard_text() == MULTILINE

        # a selection without a fold is right as the item puts it
        typist.editor.unfold(1)
        typist._move(0, 5)
        assert typist.editor.selection_clipboard_text() is None

    def test_other_languages_have_nothing_to_fold(self, qapp):
        typist = make_editor(MULTILINE, language=Language.YAML)
        assert typist.editor.fold_starts() == []


class TestObjectAtCursor:
    def test_signal_follows_the_cursor(self, qapp):
        typist = make_editor(MULTILINE)
        found = []
        typist.editor.cursorObjectChanged.connect(found.append)
        for line in (3, 4, 6, 1):
            typist.at(typist.editor.position_of(line))
        assert found == [1, 0]
        assert typist.editor.object_at_cursor().index == 0

    def test_object_at_cursor_in_a_nested_object(self, qapp):
        typist = make_editor('{"a": 1}\n{\n  "b": {\n    "c": [\n      1\n    ]\n  }\n}\n')
        typist.editor.go_to(5, 0)
        found = typist.editor.object_at_cursor()
        assert (found.index, found.start_line, found.end_line) == (1, 2, 8)


class TestFormatAndRename:
    def test_format_document_is_one_undo_step(self, qapp):
        typist = make_editor('{\n"a": 1,   \n    "b": 2\n}')
        assert typist.editor.format_document()
        assert typist.text == '{\n  "a": 1,\n  "b": 2\n}\n'
        assert not typist.editor.format_document()
        typist.editor.undo()
        assert typist.text == '{\n"a": 1,   \n    "b": 2\n}'

    def test_format_with_the_keys(self, qapp):
        typist = make_editor('{\n"a": 1\n}')
        typist.key(K.Key_L, CTRL | ALT)
        assert typist.text == '{\n  "a": 1\n}\n'

    def test_rename_id(self, qapp):
        typist = make_editor(MULTILINE)
        typist.editor.go_to(2, 0)
        assert typist.editor.object_id == 1
        assert typist.editor.rename_id(7) is None
        assert typist.text == MULTILINE.replace('"id": 1,', '"id": 7,').replace('"parentid": 1', '"parentid": 7')
        assert typist.editor.cursor_line_column[0] == 2
        assert "already used" in typist.editor.rename_id(2)


class TestMarks:
    def test_matching_brackets_are_marked(self, qapp):
        typist = make_editor('{"a": [1]}')
        typist.editor.go_to(1, 0)
        assert len([m for m in typist.editor.cursorMarks if m["kind"] == "bracket"]) == 2
        typist.editor.go_to(1, 5)
        assert [m for m in typist.editor.cursorMarks if m["kind"] == "bracket"] == []

    def test_lines_are_flashed_until_typing(self, qapp):
        typist = make_editor(MULTILINE)
        typist.editor.flash_lines(1, 5)
        assert typist.editor.flashed_lines == (1, 5)
        assert [m for m in typist.editor.marks if m["kind"] == "flash"]
        typist.type("x")
        assert typist.editor.flashed_lines is None

    def test_color_swatches_in_the_gutter(self, qapp):
        typist = make_editor('{"bg_color": "#FF0000", "text_color": "#00FF00"}\n{"a": 1}')
        assert typist.editor.gutter[0]["swatch"] == ["#ffff0000", "#ff00ff00"]
        assert typist.editor.gutter[1]["swatch"] == []

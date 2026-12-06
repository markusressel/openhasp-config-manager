"""
What the widget editor's tests (`tests/gui/code_editor/`) check and `file_editor_test.py` and `links_and_hover_test.py`
don't yet, through the `FileEditor` of the Code view on a document without a window: the syntax colors (the highlighter
of the view), the card of the hover, the completion of directives and .cmd files, and details of typing, search,
folding and the objects at the cursor.
"""

from pathlib import Path
from typing import List, Optional, Tuple

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor

from openhasp_config_manager.gui.domain.problems import Severity
from openhasp_config_manager.gui.domain.source.issues import SourceIssue
from openhasp_config_manager.gui.domain.source.search import SearchQuery
from openhasp_config_manager.gui.domain.source.syntax import Language, TokenKind
from openhasp_config_manager.gui.qtcore.highlighter import syntax_color
from openhasp_config_manager.gui.quick.code.file_editor import HINT_ALPHA
from tests.gui.helpers import wait_until
from tests.gui.quick.code.helpers import CTRL, Typist, make_editor

K = Qt.Key
MULTILINE = '{\n  "page": 1,\n  "id": 1,\n  "text": "a"\n}\n{"page": 1, "id": 2, "parentid": 1}\n'
DIRECTIVE_OBJECT = '{\n  "vars": {"id": 1},\n  "for": {"i": [1]},\n  "!include": "a.jsonl"\n}\n'


def _formats(typist: Typist, line: int):
    """:return: the formats of a line of the view (from 1)"""
    return typist.view.document.findBlockByNumber(line - 1).layout().formats()


def _color_at(typist: Typist, line: int, column: int) -> Optional[QColor]:
    """:return: the text color the highlighter gave a character (line from 1, column from 0)"""
    for fmt in _formats(typist, line):
        if fmt.start <= column < fmt.start + fmt.length:
            return fmt.format.foreground().color()
    return None


def _colors(typist: Typist, line: int) -> List[Tuple[str, str]]:
    """:return: (text, color) of the highlighted ranges of a line (from 1)"""
    text = typist.view.document.findBlockByNumber(line - 1).text()
    return [(text[fmt.start : fmt.start + fmt.length], fmt.format.foreground().color().name()) for fmt in _formats(typist, line)]


def _is_directive(typist: Typist, line: int, column: int) -> bool:
    return _color_at(typist, line, column) == syntax_color(TokenKind.DIRECTIVE, typist.editor.dark)


def _insert_at_end_of_line(typist: Typist, line: int, text: str):
    """Type `text` at the end of a line, as the item would (one change of its document)."""
    block = typist.view.document.findBlockByNumber(line - 1)
    end = block.position() + len(block.text())
    typist._replace(end, end, text)


def _point(typist: Typist, position: int):
    """:return: the middle of the character at a position of the file (no folds), in the coordinates of the text"""
    rect = typist.view.rectangle(position)
    after = typist.view.rectangle(position + 1)
    return (rect.left() + after.left()) / 2, rect.center().y()


def _card(typist: Typist, prefix: str):
    return typist.editor.card_content_at(len(prefix))


class TestSyntaxColors:
    """Ports of `highlighter_test.py` and the colors of `links_and_docs_test.py` (the highlighter of the view)."""

    def test_vars_and_for_before_the_include_of_a_one_line_object(self, qapp):
        typist = make_editor('{"vars": {"id": 1}, "for": {"i": [1]}, "!include": "a.jsonl"}\n{"vars": 1}\n')
        assert _is_directive(typist, 1, 1)
        assert _is_directive(typist, 1, 21)
        assert not _is_directive(typist, 1, 10)
        assert not _is_directive(typist, 2, 1)

    def test_vars_and_for_before_the_include_of_a_multi_line_object(self, qapp):
        typist = make_editor(DIRECTIVE_OBJECT + '{\n  "vars": 1\n}\n')
        assert _is_directive(typist, 2, 2)
        assert _is_directive(typist, 3, 2)
        assert _is_directive(typist, 4, 2)
        assert not _is_directive(typist, 2, 11)
        assert not _is_directive(typist, 7, 2)

    def test_adding_or_removing_the_include_below_changes_the_keys_above(self, qapp):
        typist = make_editor('{\n  "vars": {"id": 1},\n  "page": 1\n}\n')
        assert not _is_directive(typist, 2, 2)

        _insert_at_end_of_line(typist, 3, ',\n  "!include": "a.jsonl"')
        assert _is_directive(typist, 2, 2)

        typist.key(K.Key_Z, CTRL)
        assert not _is_directive(typist, 2, 2)

    def test_a_new_theme_keeps_the_directive_keys(self, qapp):
        typist = make_editor('{\n  "vars": {"id": 1},\n  "page": 1\n}\n')
        typist.editor.dark = False

        _insert_at_end_of_line(typist, 3, ',\n  "!include": "a.jsonl"')

        # in the colors of the new theme
        assert _color_at(typist, 2, 2) == syntax_color(TokenKind.DIRECTIVE, False)

    def test_the_keys_of_a_directive_have_their_own_color(self, qapp):
        typist = make_editor('{\n  "!include": "a.jsonl",\n  "vars": {"vars": 1}\n}\n{"vars": 1}')
        dark = typist.editor.dark
        directive, key = syntax_color(TokenKind.DIRECTIVE, dark).name(), syntax_color(TokenKind.KEY, dark).name()
        assert ('"!include"', directive) in _colors(typist, 2)
        # the key of the directive, and a variable named like it
        assert _colors(typist, 3)[0] == ('"vars"', directive)
        assert ('"vars"', key) in _colors(typist, 3)
        assert ('"vars"', key) in _colors(typist, 5)

        # the directive goes away: the lines after it are colored again
        typist.at(typist.text.index("!include"))
        typist.type("x")
        assert _colors(typist, 3)[0] == ('"vars"', key)

    def test_placeholder_has_its_own_color(self, qapp):
        typist = make_editor('{"text": "%ip%"}')
        dark = typist.editor.dark
        assert _color_at(typist, 1, len('{"text": "')) == syntax_color(TokenKind.PLACEHOLDER, dark)
        assert syntax_color(TokenKind.PLACEHOLDER, dark) not in (
            syntax_color(TokenKind.STRING, dark),
            syntax_color(TokenKind.TEMPLATE, dark),
        )

    def test_a_hint_dims_the_text_but_not_a_color_string(self, qapp):
        # GIVEN: an unused variable (a hint) with a color: dimmed text would be white on the white color
        typist = make_editor('  text_color: "#E8EAF0"\n', path=Path("/cfg/common/vars.yaml"))

        typist.editor.set_hints([SourceIssue(1, 2, 22, Severity.HINT, "unused")])

        # THEN: the key is dimmed, the color string is not (it keeps its colors, on its color)
        formats = {(fmt.start, fmt.start + fmt.length): fmt.format for fmt in _formats(typist, 1)}
        key = next(fmt for (start, end), fmt in formats.items() if start <= 2 < end)
        color = next(fmt for (start, end), fmt in formats.items() if start <= 15 < end)
        assert key.foreground().color().alpha() == HINT_ALPHA
        assert color.foreground().color().alpha() == 255
        assert color.background().color().name() == "#e8eaf0"


class TestHoverCard:
    """Ports of the card of the hover of `links_and_docs_test.py`."""

    def test_card_explains_a_placeholder(self, qapp):
        typist = make_editor('{"obj": "btn", "text": "%ip%"}')
        content = _card(typist, '{"obj": "btn", "text": "%i')
        assert content.help is not None and content.help.name == "%ip%"
        assert "IP address" in content.help.summary
        assert content.help.url == "https://www.openhasp.com/0.7.0/design/data-types/#variables"

    def test_card_explains_the_default_properties_of_the_theme(self, qapp):
        typist = make_editor("theme:\n  obj:\n    btn:\n      bg_color04: '#fff'\n", path=Path("/cfg/common/vars.yaml"))
        content = _card(typist, "theme:\n  obj:\n    btn:\n      bg_")
        assert content.help is not None and content.help.name == "bg_color04"

    def test_card_content_of_parts_states_and_commands(self, qapp):
        typist = make_editor('{"src": "x", "text_color02": 1}')
        assert "`L:/image.png`" in _card(typist, '{"sr').help.summary
        found = _card(typist, '{"src": "x", "text_c').help
        assert found.name == "text_color02" and dict(found.details)["State"] == "2: pressed, not toggled"

        typist = make_editor('{"obj": "switch", "bg_color10": 1}')
        assert dict(_card(typist, '{"obj": "switch", "bg_c').help.details)["Part"] == "1: the indicator (the colored track)"

        typist = make_editor("run x", language=Language.CMD)
        assert _card(typist, "ru").is_empty()

    def test_card_of_a_part_of_a_variable_is_its_value(self, qapp):
        typist = make_editor('{"h": "{{ header.height }}"}')
        typist.editor.set_value_source(lambda name: 44 if name == "header.height" else {"height": 44}, lambda text: "44")
        assert _card(typist, '{"h": "{{ hea').help.summary == "`{height}`"

    def test_the_card_says_what_kind_of_name_it_explains_and_links_the_docs(self, qapp):
        typist = make_editor('{"w": "33%"}')
        typist.editor.mouseMoved(*_point(typist, len('{"')), False)
        wait_until(lambda: typist.editor.hover["shown"], 1000)
        assert typist.editor.hover["help"]["kind"] == "Property of every object"
        assert "openhasp.com" in typist.editor.hover["help"]["url"]

    def test_the_card_goes_away_after_the_mouse_left_the_property(self, qapp):
        typist = make_editor('{"w": "33%", "h": 1}\n\n\n')
        typist.editor.mouseMoved(*_point(typist, len('{"')), False)
        wait_until(lambda: typist.editor.hover["shown"], 1000)

        # WHEN: the mouse rests where nothing is explained
        typist.editor.mouseMoved(*_point(typist, len(typist.text) - 1), False)

        # THEN
        wait_until(lambda: not typist.editor.hover["shown"], 1000)

    def test_the_card_moves_to_the_next_property(self, qapp):
        typist = make_editor('{"w": "33%", "h": 1}')
        typist.editor.mouseMoved(*_point(typist, len('{"')), False)
        wait_until(lambda: typist.editor.hover["help"]["name"] == "w", 1000)

        typist.editor.mouseMoved(*_point(typist, len('{"w": "33%", "h')), False)

        wait_until(lambda: typist.editor.hover["help"]["name"] == "h", 1000)
        assert typist.editor.hover["shown"]

    def test_moving_the_cursor_and_ctrl_alone(self, qapp):
        typist = make_editor('{"w": "33%"}')
        typist.editor.mouseMoved(*_point(typist, len('{"')), False)
        wait_until(lambda: typist.editor.hover["shown"], 1000)

        # Ctrl alone keeps the card (its text can be copied with it)
        typist.key(K.Key_Control, CTRL)
        assert typist.editor.hover["shown"]

        # a key that moves the cursor ends it
        typist.key(K.Key_End)
        assert not typist.editor.hover["shown"]

    def test_values_after_the_lines_are_rendered_once_until_refreshed(self, qapp):
        typist = make_editor('{"h": "{{ header.height }}"}\n{"x": 1}')
        calls = []
        typist.editor.set_value_source(lambda name: 44, lambda text: calls.append(text) or "44")

        typist.editor.set_show_values(True)
        assert [m["text"] for m in typist.editor.marks if m["kind"] == "values"] == ["= 44"]
        typist.editor.set_show_values(False)
        typist.editor.set_show_values(True)
        assert calls == ["{{ header.height }}"]

        typist.editor.refresh_values()
        assert [m["text"] for m in typist.editor.marks if m["kind"] == "values"] == ["= 44"]
        assert calls == ["{{ header.height }}"] * 2


class TestColorsOfLines:
    def test_the_swatch_has_color_strings_and_templates_rendering_to_colors(self, qapp):
        typist = make_editor('{"bg_color": "#FF0000", "text_color": "{{ c }}"}\n{"x": 1}')
        typist.editor.set_value_source(lambda name: None, lambda text: "#00FF00")
        assert typist.editor.gutter[0]["swatch"] == ["#ffff0000", "#ff00ff00"]
        assert typist.editor.gutter[1]["swatch"] == []


class TestFlash:
    def test_lines_are_highlighted_for_a_moment(self, qapp):
        typist = make_editor('{\n  "page": 1,\n  "id": 2\n}\n')
        typist.editor.flash_lines(1, 4, duration_ms=50)
        assert typist.editor.flashed_lines == (1, 4)
        # a slow machine (CI) may need longer than the duration
        wait_until(lambda: typist.editor.flashed_lines is None)
        assert not [m for m in typist.editor.marks if m["kind"] == "flash"]

    def test_a_click_or_a_reload_end_the_highlight(self, qapp):
        typist = make_editor('{"page": 1}\n')
        typist.editor.flash_lines(1, 1)
        typist.editor.mousePressed()
        assert typist.editor.flashed_lines is None

        typist.editor.flash_lines(1, 1)
        typist.editor.set_text('{"page": 2}\n')
        assert typist.editor.flashed_lines is None


class TestCompletionDetails:
    def test_text_values_start_inside_their_quotes(self, qapp):
        typist = make_editor("{\n  ").at(4)
        typist.type("alig")
        typist.key(K.Key_Return)
        assert typist.text == '{\n  "align": ""'
        typist.key(K.Key_Escape)
        typist.type("left")
        assert typist.text == '{\n  "align": "left"'

    def test_the_values_show_after_a_property_is_chosen(self, qapp):
        typist = make_editor('{"obj": "label", ').at(17)
        typist.type('"mod')
        typist.key(K.Key_Return)
        assert typist.text.startswith('{"obj": "label", "mode": ""')
        completion = typist.editor.completion
        assert completion["shown"] and completion["words"][:3] == ["expand", "break", "dots"]

    def test_nothing_before_the_quote_outside_of_objects(self, qapp):
        typist = make_editor("")
        typist.type("alig")
        assert not typist.editor.completion["shown"]

    def test_the_explanation_of_the_highlighted_entry(self, qapp):
        typist = make_editor('{"obj": "slider", "va').at(21)
        typist.key(K.Key_Space, CTRL)
        help = typist.editor.completion["help"]
        assert help["shown"] and help["name"] == "val" and "current value" in help["summary"]
        assert help["kind"] == "slider property"
        typist.key(K.Key_Escape)
        assert not typist.editor.completion["help"]["shown"]

    def test_a_chosen_placeholder_puts_the_cursor_after_it(self, qapp):
        typist = make_editor("")
        typist.type('{"obj": "label", "text": "%ho')
        assert typist.editor.completion["help"]["name"] == "%hostname%"
        typist.key(K.Key_Return)
        assert typist.editor.cursor_line_column[1] == len('{"obj": "label", "text": "%hostname%') + 1

    def test_the_path_of_an_include_is_completed(self, qapp):
        typist = make_editor("")
        typist.editor.sources.include_paths = lambda: ["common/parts/tile.jsonl", "common/page.jsonl"]

        typist.type('{"!include": "common/pa')

        assert typist.editor.completion["words"] == ["common/page.jsonl", "common/parts/tile.jsonl"]
        typist.key(K.Key_Down)
        typist.key(K.Key_Return)
        assert typist.text.startswith('{"!include": "common/parts/tile.jsonl"')

    def test_a_run_of_a_cmd_file_completes_the_command_and_the_file(self, qapp):
        typist = make_editor("", path=Path("/cfg/devices/d/boot.cmd"))
        typist.editor.sources.run_targets = lambda: ["pages.jsonl", "boot.cmd"]

        typist.type("ru")
        assert typist.editor.completion["words"] == ["run"]
        assert typist.editor.completion["help"]["kind"] == "Command"
        typist.key(K.Key_Return)

        # the files show right away
        assert typist.editor.completion["words"] == ["L:/boot.cmd", "L:/pages.jsonl"]
        typist.key(K.Key_Down)
        typist.key(K.Key_Return)
        assert typist.text == "run L:/pages.jsonl"

    def test_an_object_of_a_cmd_file_gets_the_properties_of_its_type(self, qapp):
        typist = make_editor("", path=Path("/cfg/devices/d/boot.cmd"))
        typist.editor.sources.object_types = lambda: {"p1b2": "dropdown"}

        typist.type("p1b2.op")

        words = typist.editor.completion["words"]
        assert "open" in words
        typist.editor.setCompletionIndex(words.index("open"))
        assert typist.editor.completion["help"]["kind"] == "Method of a `dropdown`"

    def test_a_directive_offers_its_keys_with_their_explanation(self, qapp):
        typist = make_editor('{"!include": "a.jsonl", "').at(25)
        typist.key(K.Key_Space, CTRL)
        assert typist.editor.completion["words"] == ["for", "vars"]
        assert typist.editor.completion["help"]["kind"] == "Key of an `!include`"


class TestTypingDetails:
    def test_tab_indents_to_the_next_stop(self, qapp):
        typist = make_editor("a").at(1)
        typist.key(K.Key_Tab)
        assert typist.text == "a "
        typist.key(K.Key_Tab)
        assert typist.text == "a   "

    def test_backtab_without_indentation_changes_nothing(self, qapp):
        typist = make_editor("a\n\nb").at(4, anchor=0)
        typist.key(K.Key_Backtab)
        assert typist.text == "a\n\nb"


class TestSearchDetails:
    def test_an_empty_search_is_valid_and_finds_nothing(self, qapp):
        typist = make_editor("ab")
        assert typist.editor.set_search(SearchQuery(""))
        assert not typist.editor.find_next()
        typist.editor.set_search(SearchQuery("zzz"))
        assert not typist.editor.find_next(forward=False)

    def test_replace_without_search(self, qapp):
        typist = make_editor("ab")
        assert typist.editor.replace_all("x") == 0
        assert not typist.editor.replace_current("x")
        assert typist.text == "ab"


class TestBracketsDetails:
    def _brackets(self, typist: Typist):
        return [m for m in typist.editor.cursorMarks if m["kind"] == "bracket"]

    def test_at_the_end_of_the_text_and_not_closed(self, qapp):
        typist = make_editor('{"a": [1]}')
        typist.at(len(typist.text))
        assert len(self._brackets(typist)) == 2

        # a bracket that isn't closed: the "not closed" problem, no brackets
        typist = make_editor("{")
        typist.editor.go_to(1, 0)
        assert self._brackets(typist) == []
        assert [issue.line for issue in typist.editor.issues] == [1]

    def test_over_several_lines(self, qapp):
        typist = make_editor(MULTILINE)
        typist.editor.go_to(5, 0)
        marks = self._brackets(typist)
        assert len(marks) == 2
        # the bracket after the cursor (line 5) and its partner (line 1)
        tops = sorted(mark["y"] for mark in marks)
        assert tops[0] == typist.view.rectangle(0).top() and tops[1] == typist.view.rectangle(typist.editor.position_of(5)).top()

    def test_they_follow_typing(self, qapp):
        typist = make_editor('{"a": 1}\n{"b": 2}')
        typist.editor.go_to(2, 0)
        assert len(self._brackets(typist)) == 2
        # an unbalanced `[` in the first object pairs with nothing: the brackets of the second object are still marked
        typist.at(5)
        typist.key(K.Key_BracketLeft, text="[")
        typist.editor.go_to(2, 0)
        assert len(self._brackets(typist)) == 2


class TestFoldingDetails:
    def test_fold_and_unfold_at_the_cursor(self, qapp):
        typist = make_editor(MULTILINE)
        typist.editor.go_to(3, 2)
        typist.editor.foldAtCursor()
        assert typist.editor.is_folded(1)
        assert typist.editor.cursor_line_column[0] == 1  # the cursor was in the hidden lines
        typist.editor.unfoldAtCursor()
        assert not typist.editor.is_folded(1)


class TestObjectsDetails:
    def test_no_object_in_an_empty_text(self, qapp):
        typist = make_editor(MULTILINE)
        typist.editor.set_text("")
        assert typist.editor.object_at_cursor() is None

    def test_object_at_cursor_follows_typing(self, qapp):
        # GIVEN
        typist = make_editor(MULTILINE)
        found = []
        typist.editor.cursorObjectChanged.connect(found.append)
        typist.editor.go_to(6, 0)

        # WHEN: a new object is opened before the second one, in its own line (as pasted: typing would close it)
        typist._replace(typist.editor.cursor, typist.editor.cursor, "{\n")
        typist.editor.typed("")

        # THEN: the cursor is in the new object: it isn't closed, so it reaches over the second one to the last line
        assert (typist.editor.object_at_cursor().start_line, typist.editor.object_at_cursor().end_line) == (6, 8)
        assert typist.editor.fold_starts() == [1, 6]
        # closed before the second one, on its line
        typist._replace(typist.editor.cursor, typist.editor.cursor, "}")
        typist.editor.go_to(6, 0)
        assert (typist.editor.object_at_cursor().start_line, typist.editor.object_at_cursor().end_line) == (6, 7)
        assert typist.editor.fold_starts() == [1]
        typist.editor.go_to(7, 0)
        assert typist.editor.object_at_cursor().index == 1
        assert typist.editor.objects()[2].start_line == 7
        typist.editor.go_to(8, 0)
        assert typist.editor.object_at_cursor() is None
        typist.editor.go_to(2, 0)
        assert typist.editor.object_at_cursor().index == 0
        assert found == [1, -1, 0]

    def test_the_value_of_a_key_over_several_lines(self, qapp):
        typist = make_editor('{"a": 1}\n{\n  "b": {\n    "c": [\n      1\n    ]\n  }\n}\n')
        typist.editor.go_to(5, 0)
        assert typist.editor.object_at_cursor().get("b").value_end_line == 7


class TestRenameDetails:
    def test_rename_without_an_object(self, qapp):
        typist = make_editor("// nothing")
        assert typist.editor.object_id is None
        assert "no object" in typist.editor.rename_id(2)

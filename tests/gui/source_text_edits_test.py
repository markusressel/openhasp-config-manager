"""The edits of the text editor on the text of a file (`gui/domain/source/text_edits.py`): the cases of the widget editor."""

from openhasp_config_manager.gui.domain.source.syntax import Language
from openhasp_config_manager.gui.domain.source.text_edits import (
    comment_lines,
    delete_pair,
    duplicate_lines,
    indent,
    move_selection,
    new_line,
    replacement,
    selected_lines,
    type_over,
    type_pair,
)


def typed(text: str, edit) -> str:
    """The text after the edit, with `|` at the cursor."""
    after = edit.apply(text)
    return after[: edit.cursor] + "|" + after[edit.cursor :]


def at(text: str):
    """A text with `|` at the cursor: the text and the cursor."""
    return text.replace("|", ""), text.index("|")


class TestPairs:
    def test_brackets_and_quotes_are_closed(self):
        text, cursor = at('{"a": |}')
        assert typed(text, type_pair(text, cursor, cursor, "[")) == '{"a": [|]}'
        assert typed(text, type_pair(text, cursor, cursor, '"')) == '{"a": "|"}'

    def test_no_pair_in_front_of_a_word_or_after_one_for_a_quote(self):
        text, cursor = at("|abc")
        assert type_pair(text, cursor, cursor, "{") is None
        text, cursor = at("abc|")
        assert type_pair(text, cursor, cursor, '"') is None

    def test_a_selection_is_wrapped(self):
        text = "x abc y"
        edit = type_pair(text, 2, 5, '"')
        assert edit.apply(text) == 'x "abc" y'

    def test_the_closing_character_is_typed_over(self):
        text, cursor = at('{"a"|}')
        assert type_over(text, cursor, cursor, "}") == cursor + 1
        assert type_over(text, cursor, cursor, "]") is None
        assert type_over(text, cursor - 1, cursor, "}") is None

    def test_backspace_removes_the_pair(self):
        text, cursor = at("[|]")
        assert typed(text, delete_pair(text, cursor, cursor)) == "|"
        text, cursor = at("[|x]")
        assert delete_pair(text, cursor, cursor) is None


class TestLines:
    def test_enter_keeps_the_indentation(self):
        text, cursor = at('  "a": 1,|')
        assert typed(text, new_line(text, cursor, cursor, Language.JSONL)) == '  "a": 1,\n  |'

    def test_enter_between_brackets_opens_a_block(self):
        text, cursor = at("{|}")
        assert typed(text, new_line(text, cursor, cursor, Language.JSONL)) == "{\n  |\n}"

    def test_enter_replaces_the_selection(self):
        text = "ab cd"
        assert new_line(text, 2, 3, Language.JSONL).apply(text) == "ab\ncd"

    def test_tab_indents_to_the_next_stop(self):
        text, cursor = at("a|")
        assert typed(text, indent(text, cursor, cursor, True)) == "a |"
        text, cursor = at("ab|")
        assert typed(text, indent(text, cursor, cursor, True)) == "ab  |"

    def test_tab_and_backtab_on_lines(self):
        text = "a\nb\n\nc"
        edit = indent(text, 0, len(text), True)
        assert edit.apply(text) == "  a\n  b\n\n  c"
        assert (edit.anchor, edit.cursor) == (0, len(edit.apply(text)))
        indented = edit.apply(text)
        assert indent(indented, 0, len(indented), False).apply(indented) == text
        assert indent(text, 0, 0, False) is None

    def test_a_selection_that_ends_at_the_start_of_a_line_leaves_it_out(self):
        text = "a\nb\nc"
        assert selected_lines(text, 0, 2) == (0, 1)
        assert selected_lines(text, 0, 3) == (0, 3)

    def test_comment_and_duplicate(self):
        text = '{"a": 1}\n{"b": 2}'
        commented = comment_lines(text, 0, 0, Language.JSONL)
        assert commented.apply(text) == '// {"a": 1}\n{"b": 2}'
        again = commented.apply(text)
        assert comment_lines(again, 0, 0, Language.JSONL).apply(again) == text
        assert comment_lines(text, 0, 0, Language.TEXT) is None
        duplicated = duplicate_lines(text, 2, 2)
        assert typed(text, duplicated) == '{"a": 1}\n{"a": 1}|\n{"b": 2}'


class TestReplacement:
    def test_only_the_part_that_differs_and_the_cursor_keeps_its_line(self):
        old, new = "a\n b\nc", "a\n  b\nc"
        edit = replacement(old, new, old.index("c"))
        assert (edit.position, edit.removed, edit.text) == (3, 0, " ")
        assert edit.apply(old) == new
        assert new[edit.cursor] == "c"

    def test_the_same_text_is_no_edit(self):
        assert replacement("abc", "abc", 1) is None


class TestMoveSelection:
    def test_the_selection_moves_before_or_after_itself_and_stays_selected(self):
        text = "one two three"
        back = move_selection(text, 4, 8, 0)
        assert back.apply(text) == "two one three"
        assert back.apply(text)[back.anchor : back.cursor] == "two "
        ahead = move_selection(text, 0, 4, len(text))
        assert ahead.apply(text) == "two threeone "
        assert ahead.apply(text)[ahead.anchor : ahead.cursor] == "one "

    def test_a_copy_leaves_the_selection(self):
        text = "ab cd"
        edit = move_selection(text, 3, 5, 0, copy=True)
        assert edit.apply(text) == "cdab cd" and (edit.anchor, edit.cursor) == (0, 2)

    def test_no_selection_or_a_drop_into_itself_is_no_edit(self):
        assert move_selection("abc", 1, 1, 0) is None
        assert move_selection("abcdef", 1, 4, 2) is None
        assert move_selection("abcdef", 1, 4, 4) is None
        assert move_selection("abcdef", 1, 4, 1, copy=True) is not None

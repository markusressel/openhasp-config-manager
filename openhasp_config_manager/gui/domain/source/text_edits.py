"""
The edits of the text editor that are more than typing a character, on the text of a file and its selection: brackets and
quotes, new lines, indentation, comments, duplicated lines (the port of the widget editor's `EditorEdits` for the editor in
Qt Quick, which works on the file's text and shows a projection of it, see `folding.py`). Qt-free.

A selection is `(anchor, cursor)`: the cursor is where it was moved to, the anchor where it started (the same position
without a selection). Every function returns one `TextEdit` (one step of the undo history), or None if the key does what
it does anyway.
"""

from dataclasses import dataclass
from typing import List, Optional, Tuple

from openhasp_config_manager.gui.domain.source.edit import INDENT, indent_for_new_line, toggle_comment
from openhasp_config_manager.gui.domain.source.syntax import Language

PAIRS = {"{": "}", "[": "]", '"': '"'}


@dataclass(frozen=True)
class TextEdit:
    """Replace `removed` characters at `position` with `text`, then select `anchor`..`cursor`."""

    position: int
    removed: int
    text: str
    cursor: int
    anchor: int

    def apply(self, text: str) -> str:
        return text[: self.position] + self.text + text[self.position + self.removed :]


def _line_around(text: str, position: int) -> Tuple[int, int]:
    """:return: the start of the line of a position, and its end (before the line break)"""
    start = text.rfind("\n", 0, position) + 1
    end = text.find("\n", position)
    return start, len(text) if end < 0 else end


def text_around(text: str, cursor: int) -> Tuple[str, str]:
    """:return: the text of the line before the cursor, and after it"""
    start, end = _line_around(text, cursor)
    return text[start:cursor], text[cursor:end]


# --- brackets and quotes ---


def new_line(text: str, anchor: int, cursor: int, language: Language) -> TextEdit:
    """Enter: a line break with the indentation of the line (one level more after an opening bracket); between `{}` a block."""
    start, end = sorted((anchor, cursor))
    before, _ = text_around(text, start)
    _, after = text_around(text, end)
    indent = indent_for_new_line(before, language)
    stripped = before.rstrip()
    if stripped.endswith(("{", "[")) and after.lstrip().startswith(PAIRS[stripped[-1]]):
        base = indent[: -len(INDENT)] if indent.endswith(INDENT) else indent
        inserted = "\n" + indent + "\n" + base
        position = start + 1 + len(indent)
    else:
        inserted = "\n" + indent
        position = start + len(inserted)
    return TextEdit(start, end - start, inserted, position, position)


def type_over(text: str, anchor: int, cursor: int, char: str) -> Optional[int]:
    """Typing a closing bracket or quote in front of the same one moves behind it. :return: the new cursor, None if not"""
    if anchor != cursor or cursor >= len(text) or text[cursor] != char:
        return None
    return cursor + 1


def type_pair(text: str, anchor: int, cursor: int, char: str) -> Optional[TextEdit]:
    """Typing an opening bracket or quote writes the closing one too (around a selection), unless a word follows."""
    if anchor != cursor:
        start, end = sorted((anchor, cursor))
        inserted = char + text[start:end] + PAIRS[char]
        return TextEdit(start, end - start, inserted, start + len(inserted), start + len(inserted))
    before, after = text_around(text, cursor)
    if after[:1].isalnum() or (char == '"' and (before[-1:].isalnum() or before[-1:] == "\\")):
        return None
    return TextEdit(cursor, 0, char + PAIRS[char], cursor + 1, cursor + 1)


def delete_pair(text: str, anchor: int, cursor: int) -> Optional[TextEdit]:
    """Backspace between an opening bracket or quote and its closing one removes both."""
    if anchor != cursor:
        return None
    before, after = text_around(text, cursor)
    if not before or not after or PAIRS.get(before[-1]) != after[0]:
        return None
    return TextEdit(cursor - 1, 2, "", cursor - 1, cursor - 1)


# --- lines ---


def selected_lines(text: str, anchor: int, cursor: int) -> Tuple[int, int]:
    """
    :return: the start of the first selected line and the end of the last one (of the cursor's line without a selection);
        a selection that ends at the start of a line leaves that line out
    """
    start, end = sorted((anchor, cursor))
    first, _ = _line_around(text, start)
    if end > start and text.rfind("\n", 0, end) + 1 == end:
        end -= 1
    _, last = _line_around(text, end)
    return first, last


def _replace_lines(text: str, anchor: int, cursor: int, change) -> Optional[TextEdit]:
    start, end = selected_lines(text, anchor, cursor)
    lines = text[start:end].split("\n")
    new_lines: List[str] = change(lines)
    if new_lines == lines:
        return None
    replacement = "\n".join(new_lines)
    return TextEdit(start, end - start, replacement, start + len(replacement), start)


def comment_lines(text: str, anchor: int, cursor: int, language: Language) -> Optional[TextEdit]:
    """Ctrl+/: comment the selected lines out, or in if all of them are comments. Selects the lines."""
    return _replace_lines(text, anchor, cursor, lambda lines: toggle_comment(lines, language))


def duplicate_lines(text: str, anchor: int, cursor: int) -> TextEdit:
    """Ctrl+D: the selected lines again below them, the cursor at the end of the copy."""
    start, end = selected_lines(text, anchor, cursor)
    inserted = "\n" + text[start:end]
    return TextEdit(end, 0, inserted, end + len(inserted), end + len(inserted))


def indent(text: str, anchor: int, cursor: int, forward: bool) -> Optional[TextEdit]:
    """Tab: spaces to the next stop (without a selection) or one level more for the selected lines; Shift+Tab: one less."""
    start, end = selected_lines(text, anchor, cursor)
    if forward and anchor == cursor and "\n" not in text[start:end] and start <= cursor:
        column = cursor - start
        spaces = " " * (len(INDENT) - column % len(INDENT))
        return TextEdit(cursor, 0, spaces, cursor + len(spaces), cursor + len(spaces))
    if forward:
        return _replace_lines(text, anchor, cursor, lambda lines: [INDENT + line if line.strip() else line for line in lines])
    return _replace_lines(
        text, anchor, cursor, lambda lines: [line[min(len(INDENT), len(line) - len(line.lstrip(" "))) :] for line in lines]
    )


# --- the whole text ---


def replacement(old: str, new: str, cursor: int) -> Optional[TextEdit]:
    """
    The edit that turns `old` into `new` (format, rename, replace all): only the part that differs, so folds and the undo
    step stay small. The cursor stays on its line and column, as far as the new text has them.
    """
    if old == new:
        return None
    same = 0
    limit = min(len(old), len(new))
    while same < limit and old[same] == new[same]:
        same += 1
    tail = 0
    while tail < limit - same and old[-1 - tail] == new[-1 - tail]:
        tail += 1
    line = old.count("\n", 0, cursor)
    column = cursor - (old.rfind("\n", 0, cursor) + 1)
    lines = new.split("\n")
    line = min(line, len(lines) - 1)
    position = sum(len(text) + 1 for text in lines[:line]) + min(column, len(lines[line]))
    return TextEdit(same, len(old) - same - tail, new[same : len(new) - tail], position, position)


def move_selection(text: str, anchor: int, cursor: int, to: int, copy: bool = False) -> Optional[TextEdit]:
    """
    Text dragged with the mouse and dropped at `to` (a position of the text before the move): the selection moves there,
    or a copy of it goes there (`copy`, Ctrl held when it is dropped), as in the widget editor. The moved text is selected
    after it. None if there is no selection or it is dropped into itself.
    """
    start, end = sorted((anchor, cursor))
    if start == end or not 0 <= to <= len(text) or start < to < end or (not copy and to in (start, end)):
        return None
    moved = text[start:end]
    if copy:
        return TextEdit(to, 0, moved, to + len(moved), to)
    if to < start:
        return TextEdit(to, end - to, moved + text[to:start], to + len(moved), to)
    return TextEdit(start, to - start, text[end:to] + moved, to, to - len(moved))

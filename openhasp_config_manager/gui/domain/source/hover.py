"""
What the card of the text editor shows for a place of a file: the problems of its line, and the explanation of the property,
directive or placeholder there, or the value of the variable of a template (the port of the widget editor's
`EditorHover.card_content_at`). Also the area of the text the card is about: moving the mouse inside of it keeps the card.
Qt-free.
"""

from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

from openhasp_config_manager.gui.domain.problems import Severity
from openhasp_config_manager.gui.domain.source.docs import PropertyHelp, help_at, theme_help_at
from openhasp_config_manager.gui.domain.source.issues import SourceIssue
from openhasp_config_manager.gui.domain.source.objects import SourceObject
from openhasp_config_manager.gui.domain.source.syntax import Language

_WORD = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")


@dataclass
class CardContent:
    """What a card shows: the problems first, then the explanation."""

    issues: List[Tuple[Severity, str]] = field(default_factory=list)
    help: Optional[PropertyHelp] = None

    def is_empty(self) -> bool:
        return not self.issues and self.help is None


def card_content(
    language: Language,
    text: str,
    line: str,
    line_number: int,
    column: int,
    issues: List[SourceIssue],
    object_at_line: Callable[[int], Optional[SourceObject]],
    variable_help: Callable[[str, int], Optional[PropertyHelp]],
) -> CardContent:
    """
    :param text: the whole text (YAML only reads it), `line` the text of the line `line_number` (from 1), `column` in it
    :param issues: the problems and hints of the line
    :param variable_help: the value of the variable at a column of a line (see `EditorValues.help_at`), None if none
    """
    found = None
    if language == Language.JSONL:
        at_line = object_at_line(line_number)
        found = help_at([] if at_line is None else [at_line], line, line_number, column)
        if found is None:
            found = variable_help(line, column)
    elif language == Language.YAML:
        found = theme_help_at(text, line_number, column)
    return CardContent([(issue.severity, issue.message) for issue in issues], found)


def word_at(line: str, column: int) -> Tuple[int, int]:
    """:return: the start and end of the word at a column of a line (the column alone if it is in none)"""
    start = column
    while start > 0 and line[start - 1] in _WORD:
        start -= 1
    end = column
    while end < len(line) and line[end] in _WORD:
        end += 1
    return start, end

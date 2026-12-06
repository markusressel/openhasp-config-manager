"""The syntax colors of the widget editor: `gui/qtcore/highlighter.py` in the colors of the theme of the widget window."""

from PyQt6.QtGui import QColor

from openhasp_config_manager.gui.domain.source.syntax import Language, TokenKind
from openhasp_config_manager.gui.qt.theme import ThemeMode, current_mode
from openhasp_config_manager.gui.qtcore import highlighter


def syntax_color(kind: TokenKind) -> QColor:
    return highlighter.syntax_color(kind, current_mode() == ThemeMode.DARK)


class SourceHighlighter(highlighter.SourceHighlighter):
    """Colors the lines of a document by what `source_syntax.tokenize_line` finds in them, in the theme of the window."""

    def __init__(self, document, language: Language):
        super().__init__(document, language, current_mode() == ThemeMode.DARK)

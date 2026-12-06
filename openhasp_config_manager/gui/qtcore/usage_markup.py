"""
The usages of a variable as rich text (QtGui only), for the list of usages of both windows: the line of a usage with the
usage marked, and the lines around it in the syntax colors of the editor, with the line of the usage in a lighter
background (`gui/qt/widgets/source/usages_popup.py`, `gui/quick/code/backend.py`).
"""

import html
from dataclasses import dataclass
from typing import List, Optional, Tuple

from PyQt6.QtGui import QColor

from openhasp_config_manager.gui.domain.source.syntax import Language, TokenKind, tokenize_line
from openhasp_config_manager.gui.domain.variables.usage_preview import UsagePreview
from openhasp_config_manager.gui.domain.variables.usages import Usage
from openhasp_config_manager.gui.qtcore.highlighter import syntax_color

LINE_WIDTH = 160
"""The characters of a line that are shown in the preview; the rest is cut off, around the usage."""
BEFORE_USAGE = 50
LIST_WIDTH = 100
"""The characters of the line of a usage in the list."""
MIN_CONTRAST = 4.5
"""The contrast of text on the mark of the usage (WCAG: 4.5 for normal text)."""
MARK_STRENGTH = 0.35
LINE_STRENGTH = 0.08


def blend(color: QColor, over: QColor, alpha: float) -> QColor:
    return QColor(
        round(color.red() * alpha + over.red() * (1 - alpha)),
        round(color.green() * alpha + over.green() * (1 - alpha)),
        round(color.blue() * alpha + over.blue() * (1 - alpha)),
    )


def luminance(color: QColor) -> float:
    def linear(channel: int) -> float:
        value = channel / 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    return 0.2126 * linear(color.red()) + 0.7152 * linear(color.green()) + 0.0722 * linear(color.blue())


def contrast(first: QColor, second: QColor) -> float:
    """:return: the WCAG contrast ratio of two colors, from 1 to 21"""
    lighter, darker = sorted((luminance(first), luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def readable_on(color: QColor, background: QColor, text: QColor) -> QColor:
    """:return: the color if it can be read on the background, else the text color, else black or white"""
    for candidate in (color, text):
        if contrast(candidate, background) >= MIN_CONTRAST:
            return candidate
    return max((QColor("black"), QColor("white")), key=lambda option: contrast(option, background))


@dataclass(frozen=True)
class MarkupColors:
    """The colors of the markup: of the text, of what is muted (line numbers, `…`), the backgrounds of the usage."""

    text: QColor
    muted: QColor
    mark: QColor
    """The background of the usage itself."""
    line: QColor
    """The background of the line of the usage in the preview."""
    dark: bool
    """The syntax colors of the dark theme (else of the light one)."""

    @staticmethod
    def of(text: QColor, muted: QColor, highlight: QColor, base: QColor, dark: bool) -> "MarkupColors":
        """:param highlight: the color the usage is marked in, `base` the background of the text"""
        return MarkupColors(text, muted, blend(highlight, base, MARK_STRENGTH), blend(text, base, LINE_STRENGTH), dark)


def span(text: str, color: str, background: str = "", bold: bool = False) -> str:
    style = f"color:{color};"
    if background:
        style += f"background-color:{background};"
    if bold:
        style += "font-weight:bold;"
    return f'<span style="{style}">{html.escape(text)}</span>'


def line_html(
    line: str,
    language: Language,
    colors: MarkupColors,
    mark: Optional[Tuple[int, int]],
    start: int = 0,
    end: Optional[int] = None,
) -> str:
    """
    :param mark: where in the line the usage is (column, length)
    :param start: where the shown part of the line starts
    :param end: where the shown part of the line ends
    :return: a part of a line as syntax highlighted HTML, with the usage marked
    """
    end = len(line) if end is None else end
    muted = colors.muted.name()
    tokens = tokenize_line(line, language)
    bounds = {start, end}
    for token in tokens:
        bounds.update((token.start, token.end))
    if mark is not None:
        bounds.update((mark[0], mark[0] + mark[1]))

    parts = [span("…", muted)] if start > 0 else []
    edges = sorted(edge for edge in bounds if start <= edge <= end)
    for left, right in zip(edges, edges[1:]):
        token = next((token for token in tokens if token.start <= left < token.end), None)
        color = colors.text
        if token is not None:
            color = syntax_color(TokenKind.STRING if token.kind == TokenKind.COLOR else token.kind, colors.dark)
        marked = mark is not None and mark[0] <= left < mark[0] + mark[1]
        if marked:
            color = readable_on(color, colors.mark, colors.text)
        parts.append(span(line[left:right], color.name(), colors.mark.name() if marked else "", marked))
    if end < len(line):
        parts.append(span("…", muted))
    return "".join(parts)


def shown_part(line: str, column: int, width: int) -> Tuple[int, int]:
    """:return: the start and end of the part of a line that is shown: the start of the line, or around the usage if it is cut"""
    start = max(0, column - BEFORE_USAGE) if len(line) > width else 0
    return start, min(len(line), start + width)


def preview_rows(preview: UsagePreview, language: Language, colors: MarkupColors) -> List[str]:
    """:return: the lines of a preview as syntax highlighted HTML, each with its number, the usage marked"""
    number_width = len(str(preview.first_line + len(preview.lines) - 1))
    rows = []
    for index, line in enumerate(preview.lines):
        is_usage = index == preview.index
        start, end = shown_part(line, preview.column, LINE_WIDTH) if is_usage else (0, min(len(line), LINE_WIDTH))
        mark = (preview.column, preview.length) if is_usage else None
        number = span(f"{preview.first_line + index:>{number_width}}  ", colors.muted.name())
        rows.append(number + line_html(line, language, colors, mark, start, end))
    return rows


def preview_html(preview: UsagePreview, language: Language, colors: MarkupColors) -> str:
    """:return: the lines of a preview as syntax highlighted HTML, with the usage marked and its line in a lighter background"""
    rows = []
    for index, row in enumerate(preview_rows(preview, language, colors)):
        background = f"background-color:{colors.line.name()};" if index == preview.index else ""
        rows.append(f'<div style="white-space:pre;{background}">{row}</div>')
    return "".join(rows)


def usage_html(usage: Usage, line: str, language: Language, colors: MarkupColors) -> str:
    """:return: the row of a usage in the list: its position, and its line without indentation with the usage marked"""
    indent = len(line) - len(line.lstrip())
    code = line[indent:]
    column = max(0, usage.column - indent)
    start, end = shown_part(code, column, LIST_WIDTH)
    position = span(f"{usage.line}:{usage.column + 1}".ljust(8), colors.muted.name())
    return f'<span style="white-space:pre;">{position}{line_html(code, language, colors, (column, usage.length), start, end)}</span>'

"""
The editor of one open file in the Code view (`FileEditor`): the port of the widget editor (`gui/qt/widgets/code_editor`) to a
`TextEdit` of QML, which shows a projection of the file (Spike 2 of the move to Qt Quick, `docs/qt-quick-migration.md`).

The file's text is the truth (`SourceBuffer.text`, the same as `FoldedText.text`); the `TextEdit` shows the view, in which
every fold is replaced by its placeholder. Every hand-off converts: typing in the view becomes an edit of the file
(`FoldedText.edit_view`), the edits of the editor (Enter, brackets, Tab, comments, completion, search, format, rename,
undo) are edits of the file whose change of the view is applied with a `QTextCursor`. Undo and redo are ours, on the file
(the document's own undo is off, it can't tell a fold from an edit), and so are copy and cut (the view would copy the `…`).

The logic is in `gui/domain/source/` (folding, edits, search, completion, hover, issues, structure); this class keeps the
state of the file and wires it to the item: what QML draws comes from here as complete values (`gutter`, `marks`,
`cursorMarks`, `hover`, `completion`), in the coordinates of the text, computed from the layout of the document.
"""

import logging
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from PyQt6 import sip
from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QClipboard, QColor, QGuiApplication, QTextCharFormat, QTextCursor, QTextDocument, QTextOption
from PyQt6.QtQuick import QQuickItem, QQuickWindow

from openhasp_config_manager.gui.domain.colors import parse_color
from openhasp_config_manager.gui.domain.problems import Severity
from openhasp_config_manager.gui.domain.tokens import THEMES, ThemeMode
from openhasp_config_manager.gui.domain.source import text_edits
from openhasp_config_manager.gui.domain.source.buffers import SourceBuffer
from openhasp_config_manager.gui.domain.source.completion_session import (
    Completion,
    CompletionSources,
    choose,
    completion_at,
    help_of,
)
from openhasp_config_manager.gui.domain.source.docs import PropertyHelp
from openhasp_config_manager.gui.domain.source.folding import Change, FoldedText, fold_ranges, line_starts
from openhasp_config_manager.gui.domain.source.format import format_text
from openhasp_config_manager.gui.domain.source.hover import CardContent, card_content, word_at
from openhasp_config_manager.gui.domain.source.issues import SourceIssue, find_source_issues
from openhasp_config_manager.gui.domain.source.links import Link, link_at
from openhasp_config_manager.gui.domain.source.objects import SourceObject, scan_objects
from openhasp_config_manager.gui.domain.source.rename import id_at_line, rename_object_id
from openhasp_config_manager.gui.domain.source.search import Search, SearchQuery, expand
from openhasp_config_manager.gui.domain.source.structure import TextStructure
from openhasp_config_manager.gui.domain.source.syntax import Language, TokenKind, tokenize_line
from openhasp_config_manager.gui.domain.variables.definitions import Definition, key_at
from openhasp_config_manager.gui.domain.variables.references import part_at
from openhasp_config_manager.gui.domain.variables.template_values import line_colors, line_values, variable_help
from openhasp_config_manager.gui.qtcore.highlighter import SourceHighlighter
from openhasp_config_manager.gui.quick.shared.config import Background, at_once
from openhasp_config_manager.gui.quick.code.views import ItemView, TextView

log = logging.getLogger(__name__)

PARAGRAPH = "\u2029"
"""How `QTextCursor.selectedText` writes a line break."""
ISSUE_DELAY_MS = 300
"""How long after the last keystroke the text is checked for problems."""
HOVER_DELAY_MS = 120
"""How long the mouse rests on a property before its card shows (the default of Qt is about 700 ms)."""
HOVER_GRACE_MS = 300
"""How long the card stays when the mouse left the property and did not reach the card yet."""
FLASH_MS = 3000
"""How long `flash_lines` highlights lines."""
SWATCH_COLORS = 3
"""How many colors of a line the swatch in the gutter shows."""
HINT_ALPHA = 110
"""The opacity of the text of a hint (an unused variable), of 255."""


class ViewHighlighter(SourceHighlighter):
    """
    The syntax colors of the view of a file: plus the look of the placeholders of folds (they are in the view's text like any
    other text) and of hints (dimmed and italic, except a color string: dimmed, it can't be read on its color).
    """

    def __init__(self, document: QTextDocument, language: Language, dark: bool, editor: "FileEditor"):
        self._editor = editor
        self._placeholder = QTextCharFormat()
        self._hint = QTextCharFormat()
        self._hint_color = QTextCharFormat()
        self.set_colors(QColor(), QColor(), QColor())
        super().__init__(document, language, dark)

    def set_colors(self, placeholder_background: QColor, placeholder_text: QColor, text: QColor):
        self._placeholder.setBackground(placeholder_background)
        self._placeholder.setForeground(placeholder_text)
        dimmed = QColor(text)
        dimmed.setAlpha(HINT_ALPHA)
        self._hint.setForeground(dimmed)
        self._hint.setFontItalic(True)
        self._hint_color.setFontItalic(True)

    def highlightBlock(self, text: str):
        super().highlightBlock(text)
        editor = self._editor
        folded = editor.folded
        position = self.currentBlock().position()
        line = folded.file_line(self.currentBlock().blockNumber())
        for hint in editor.hints_at(line + 1):
            if folded.fold_at_line(line) is not None:
                break
            start = min(hint.column, len(text))
            end = min(start + hint.length, len(text))
            colors = [
                (token.start, token.end) for token in tokenize_line(text, editor.language) if token.kind == TokenKind.COLOR
            ]
            edges = sorted({start, end, *(edge for span in colors for edge in span if start < edge < end)})
            for left, right in zip(edges, edges[1:]):
                is_color = any(first <= left and right <= last for first, last in colors)
                if is_color:
                    fmt = QTextCharFormat(self.format(left))
                    fmt.setFontItalic(True)
                    self.setFormat(left, right - left, fmt)
                else:
                    self.setFormat(left, right - left, self._hint)
        if "…" not in text or not folded.folds:
            return
        for column, char in enumerate(text):
            if char == "…":
                found = folded.placeholder_at(position + column)
                if found is not None:
                    fold, start = found
                    self.setFormat(start - position, len(fold.placeholder), self._placeholder)


def _severity(issues: Sequence[SourceIssue]) -> str:
    if any(issue.severity == Severity.ERROR for issue in issues):
        return "error"
    return "warning" if issues else ""


def _help_dict(found: Optional[PropertyHelp]) -> Dict[str, Any]:
    """A complete dict of an explanation for QML (`shown` False without one)."""
    if found is None:
        return {"shown": False, "name": "", "kind": "", "summary": "", "details": [], "url": ""}
    return {
        "shown": True,
        "name": found.name,
        "kind": found.kind,
        "summary": found.summary,
        "details": [{"label": label, "text": text} for label, text in found.details],
        "url": found.url or "",
    }


NO_HOVER: Dict[str, Any] = {
    "shown": False,
    "x": 0,
    "y": 0,
    "height": 0,
    "issues": [],
    "help": _help_dict(None),
    "interactive": True,
}
NO_COMPLETION: Dict[str, Any] = {"shown": False, "words": [], "current": 0, "x": 0, "y": 0, "height": 0, "help": _help_dict(None)}
NO_COLOR_EDIT: Dict[str, Any] = {"shown": False, "x": 0, "y": 0, "width": 0, "height": 0, "text": ""}


class FileEditor(QObject):
    """See the module. One per open file; QML shows it with a `FileEditorView` and calls `attach` with its items."""

    # the user changed the text (not `set_text`)
    edited = pyqtSignal()
    # the problems of the text itself changed
    issuesChanged = pyqtSignal()
    # the cursor moved (also by the app)
    cursorMoved = pyqtSignal()
    # the user moved the cursor into another object (its index in the file) or out of all objects (-1)
    cursorObjectChanged = pyqtSignal(int)
    saveRequested = pyqtSignal()
    findRequested = pyqtSignal()
    renameRequested = pyqtSignal()
    # Ctrl+click on a reference to another file: its name on the plate (`pages.jsonl` for `L:/pages.jsonl`)
    linkRequested = pyqtSignal(str)
    # Ctrl+click on the path of an `!include`: the path, relative to the config directory
    includeRequested = pyqtSignal(str)
    # Ctrl+click on a part of a variable in a template whose definition is known
    definitionRequested = pyqtSignal(str)
    # Ctrl+click on the key of a variable in a YAML file: the variable, and where the mouse is (in the text)
    usagesRequested = pyqtSignal(str, float, float)
    backRequested = pyqtSignal()
    forwardRequested = pyqtSignal()
    editPartRequested = pyqtSignal()
    # Ctrl+click on a color string: QML opens the color picker at `colorEdit`
    colorPickerRequested = pyqtSignal()

    # for QML
    gutterChanged = pyqtSignal()
    marksChanged = pyqtSignal()
    cursorMarksChanged = pyqtSignal()
    hoverChanged = pyqtSignal()
    completionChanged = pyqtSignal()
    linkChanged = pyqtSignal()
    foldableChanged = pyqtSignal()
    colorEditChanged = pyqtSignal()

    def __init__(
        self, buffer: SourceBuffer, language: Language, parent: Optional[QObject] = None, background: Background = at_once
    ):
        """:param background: where the text is looked at for problems (a 5,000-line file takes a third of a second)"""
        super().__init__(parent)
        self._background = background
        self.buffer = buffer
        self.language = language
        self.folded = FoldedText(buffer.text)
        self.view: Optional[TextView] = None
        self.highlighter: Optional[ViewHighlighter] = None
        self._dark = True
        # until QML gives the theme (`setTheme`): the dark one
        theme = THEMES[ThemeMode.DARK]
        self._colors: Tuple[QColor, QColor, QColor] = (QColor(theme.border), QColor(theme.text_muted), QColor(theme.text))
        self._applying = False
        # where the cursor is, in the file: kept while no item shows the file
        self._anchor = self._cursor = 0
        self._last_view_cursor = 0
        self._structure = TextStructure(language)
        self._structure_text: Optional[str] = None
        self._objects: List[SourceObject] = []
        self._objects_text: Optional[str] = None
        self._object_index = -1
        self._text_markers: List[SourceIssue] = []
        self._app_markers: List[SourceIssue] = []
        self._hints: List[SourceIssue] = []
        self._search: Optional[Search] = None
        self._flash: Optional[Tuple[int, int]] = None
        self._hover_link: Optional[Tuple[int, Link]] = None
        self._show_values = False
        self._show_whitespace = False
        self.sources = CompletionSources()
        self.is_part: Callable[[], bool] = lambda: False
        self._find_definition: Callable[[str], Optional[Definition]] = lambda name: None
        self._variable_value: Optional[Callable[[str], Any]] = None
        self._render_text: Optional[Callable[[str], Optional[str]]] = None
        self._rendered: Dict[str, Optional[str]] = {}
        self._values: Dict[str, List[str]] = {}
        self._line_colors: Dict[str, List[str]] = {}
        self._gutter: List[Dict[str, Any]] = []
        self._marks: List[Dict[str, Any]] = []
        self._cursor_marks: List[Dict[str, Any]] = []
        self._hover: Dict[str, Any] = dict(NO_HOVER)
        self._hover_key: Any = None
        self._hover_area = QRectF()
        self._mouse = QPointF()
        self._completion: Optional[Completion] = None
        self._completion_state: Dict[str, Any] = dict(NO_COMPLETION)
        # the color string the color picker changes: its range in the file (with its quotes), whether it changed yet
        self._color_edit: Optional[Tuple[int, int, bool]] = None
        self._color_state: Dict[str, Any] = dict(NO_COLOR_EDIT)
        self._nudge_window: Optional[QQuickWindow] = None
        self._pending: set = set()
        self._fold_cache: Optional[Tuple[str, Dict[int, Tuple[int, int]]]] = None
        self._starts_cache: Optional[Tuple[str, List[int]]] = None

        self._issue_timer = QTimer(self, singleShot=True, interval=ISSUE_DELAY_MS)
        self._issue_timer.timeout.connect(self.update_issues)
        self._flash_timer = QTimer(self, singleShot=True)
        self._flash_timer.timeout.connect(self.end_flash)
        self._hover_timer = QTimer(self, singleShot=True, interval=HOVER_DELAY_MS)
        self._hover_timer.timeout.connect(self._show_hover)
        self.grace_timer = QTimer(self, singleShot=True, interval=HOVER_GRACE_MS)
        self.grace_timer.timeout.connect(self.hide_hover)
        # the text the problems were last looked for in: an editor looks when it first shows (`attach_view`)
        self._issues_of: Optional[str] = None
        self._issue_window: Optional[QQuickWindow] = None
        QGuiApplication.clipboard().selectionChanged.connect(self._on_selection_clipboard)

    # --- the text ---

    @property
    def text(self) -> str:
        """The file's text, as edited."""
        return self.folded.text

    @property
    def path(self) -> Path:
        return self.buffer.path

    @pyqtProperty(bool, constant=True)
    def editable(self) -> bool:
        """Whether the structure of the text is known (formatting, folding, renaming): not for plain text."""
        return self.language != Language.TEXT

    @pyqtProperty(int, notify=foldableChanged)
    def lineCount(self) -> int:
        """The lines of the file (the gutter is as wide as the highest number)."""
        return self.text.count("\n") + 1

    @property
    def is_attached(self) -> bool:
        return self.view is not None

    def set_text(self, text: str):
        """Replace the text without it counting as an edit of the user (a reload): no folds, no history. The cursor stays."""
        if text == self.text:
            return
        self.end_flash()
        self.endColorEdit()
        line, column = self.cursor_line_column
        self.folded.set_text(text)
        self.buffer.set_text(text)
        self._load_view()
        self.go_to(line, column - 1, center=False)
        if self.view is not None:
            self.update_issues()
        self.foldableChanged.emit()

    @property
    def cursor_line_column(self) -> Tuple[int, int]:
        """:return: (line, column) of the cursor, both starting at 1"""
        start = self.text.rfind("\n", 0, self._cursor) + 1
        return self.text.count("\n", 0, self._cursor) + 1, self._cursor - start + 1

    @property
    def cursor(self) -> int:
        """Where the cursor is in the file."""
        return self._cursor

    @property
    def selection(self) -> Tuple[int, int]:
        """(anchor, cursor) of the selection in the file."""
        return self._anchor, self._cursor

    def selected_text(self) -> str:
        start, end = sorted(self.selection)
        return self.text[start:end]

    def position_of(self, line: int, column: int = 0) -> int:
        """:return: the position of a line (from 1) and a column (from 0) in the file, within the text"""
        lines = self.text.split("\n")
        line = min(max(line, 1), len(lines))
        return sum(len(text) + 1 for text in lines[: line - 1]) + min(max(column, 0), len(lines[line - 1]))

    def go_to(self, line: int, column: int = 0, center: bool = True):
        """Put the cursor at a line (from 1) and scroll so it is in the middle of the view; a fold hiding it opens."""
        self.set_selection(self.position_of(line, column), center=center)

    def set_selection(self, anchor: int, cursor: Optional[int] = None, center: bool = False, reveal: bool = True):
        """Select a range of the file (a cursor without `cursor`). Folds that hide a part of it open."""
        cursor = anchor if cursor is None else cursor
        limit = len(self.text)
        anchor, cursor = min(max(anchor, 0), limit), min(max(cursor, 0), limit)
        start, end = sorted((anchor, cursor))
        if reveal and self.folded.folds_over(start, end):
            self._change_view(lambda: [self.folded.unfold(fold) for fold in reversed(self.folded.folds_over(start, end))])
        self._anchor, self._cursor = anchor, cursor
        if self.view is not None:
            self._applying = True
            try:
                self.view.select(self.folded.to_view(anchor, -1), self.folded.to_view(cursor, +1 if cursor > anchor else -1))
            finally:
                self._applying = False
            self._last_view_cursor = self.view.selection()[1]
            if center:
                self.center_cursor()
            else:
                self.ensure_cursor_visible()
        self._after_cursor_moved()

    # --- the item ---

    @pyqtSlot(QObject, QObject)
    def attach(self, edit: QObject, flick: QObject):
        """QML: the `TextEdit` (in its `Flickable`) that shows the file now."""
        assert isinstance(edit, QQuickItem)
        self.attach_view(ItemView(edit, flick))
        edit.cursorPositionChanged.connect(self._on_cursor_moved)
        edit.selectionStartChanged.connect(self._on_cursor_moved)
        edit.selectionEndChanged.connect(self._on_cursor_moved)
        edit.activeFocusChanged.connect(self._on_focus_changed)
        flick.contentYChanged.connect(self._on_scrolled)
        flick.contentXChanged.connect(self._on_scrolled)
        flick.heightChanged.connect(self._on_scrolled)
        flick.widthChanged.connect(self._on_scrolled)
        edit.widthChanged.connect(self._on_layout_changed)
        edit.contentSizeChanged.connect(self._on_layout_changed)

    def shutdown(self):
        """The window closes: nothing of this editor runs any more (timers, the first frame it waits for)."""
        for timer in (self._issue_timer, self._flash_timer, self._hover_timer, self.grace_timer):
            timer.stop()
        for window, slot in ((self._issue_window, self._on_first_frame), (self._nudge_window, self._nudge)):
            if window is not None:
                try:
                    window.frameSwapped.disconnect(slot)
                except TypeError:
                    pass
        self._issue_window = self._nudge_window = None

    @pyqtSlot()
    def detach(self):
        """QML: the item goes away (the tab closes)."""
        # the document doesn't report to the editor any more before the highlighter goes (removing it reformats the text)
        if self.view is not None:
            self.view.document.contentsChange.disconnect(self._on_contents_change)
        if self.highlighter is not None:
            self.highlighter.setDocument(None)
            self.highlighter = None
        self.view = None

    def attach_view(self, view: TextView):
        """Show the file in a view (`ItemView`, or a `DocumentView` in tests): its document gets the text of the view."""
        self.view = view
        document = view.document
        document.setUndoRedoEnabled(False)
        self._load_view()
        document.contentsChange.connect(self._on_contents_change)
        self.set_show_whitespace(self._show_whitespace)
        self.set_selection(self._anchor, self._cursor, reveal=False)
        self._update_view_state()
        if self._issues_of is not self.text:
            self._check_issues_after_frame()

    def _check_issues_after_frame(self):
        """
        Look for problems once the text shows: in the window a moment (`ISSUE_DELAY_MS`) after its first frame, without a
        window at once. The check takes a quarter of a second for 5,000 lines in a thread that shares the interpreter (its
        lock): next to the load, every call of QML into Python waited for it, and the load took 600 ms instead of 400.
        """
        window = self.view.edit.window() if isinstance(self.view, ItemView) else None
        if window is None:
            self.update_issues()
            return
        if self._issue_window is None:
            self._issue_window = window
            window.frameSwapped.connect(self._on_first_frame, Qt.ConnectionType.QueuedConnection)

    def _on_first_frame(self):
        window, self._issue_window = self._issue_window, None
        if window is not None:
            try:
                window.frameSwapped.disconnect(self._on_first_frame)
            except TypeError:
                pass
        if self.view is not None and self._issues_of is not self.text and not self._issue_timer.isActive():
            self._issue_timer.start()

    def _load_view(self):
        """The view's text again, with a new highlighter attached before it (Spike 1: 0.2 s instead of 2.7 s)."""
        if self.view is None:
            return
        document = self.view.document
        self._applying = True
        try:
            if self.highlighter is not None:
                self.highlighter.setDocument(None)
            self.view.set_text("")
            self.highlighter = ViewHighlighter(document, self.language, self._dark, self)
            self.highlighter.set_colors(*self._colors)
            self.view.set_text(self.folded.view_text())
        finally:
            self._applying = False
        self._nudge_after_frame()
        self._update_view_state()

    @property
    def dark(self) -> bool:
        return self._dark

    @dark.setter
    def dark(self, dark: bool):
        self.set_theme(dark, *self._colors)

    @pyqtSlot(bool, QColor, QColor, QColor)
    def setTheme(self, dark: bool, placeholder_background: QColor, placeholder_text: QColor, text: QColor):
        """QML: the theme, and its colors for the placeholders of folds and the hints."""
        self.set_theme(dark, placeholder_background, placeholder_text, text)

    def set_theme(self, dark: bool, placeholder_background: QColor, placeholder_text: QColor, text: QColor):
        colors = (QColor(placeholder_background), QColor(placeholder_text), QColor(text))
        if dark == self._dark and colors == self._colors:
            return
        self._dark, self._colors = dark, colors
        if self.view is not None:
            # a new theme loads the text again: a rehighlight of the whole text is slower (Spike 1)
            anchor, cursor = self.selection
            top = self.view.viewport()[0]
            self._load_view()
            self.set_selection(anchor, cursor, reveal=False)
            self.view.scroll_to(top)

    def _nudge_after_frame(self):
        """
        Works around TextEdit (Qt 6.12) drawing nothing after a large change of the document that also moves the viewport
        (Spike 2): moving the viewport by a pixel after the first frame with the changed text makes it draw the visible blocks.
        """
        if not isinstance(self.view, ItemView):
            return
        window = self.view.edit.window()
        if window is None or self._nudge_window is not None:
            return
        self._nudge_window = window
        window.frameSwapped.connect(self._nudge, Qt.ConnectionType.QueuedConnection)

    def _nudge(self):
        window, self._nudge_window = self._nudge_window, None
        if window is not None:
            try:
                window.frameSwapped.disconnect(self._nudge)
            except TypeError:
                pass
        if isinstance(self.view, ItemView):
            flick = self.view.flick
            y = flick.property("contentY")
            flick.setProperty("contentY", y + 1)
            flick.setProperty("contentY", y)

    # --- changes of the view ---

    def _apply(self, changes: Sequence[Change], selection: Optional[Tuple[int, int]] = None):
        """Change the view (only the changed ranges), then select a range of the file (anchor, cursor)."""
        if self.view is not None and changes:
            self._applying = True
            try:
                cursor = QTextCursor(self.view.document)
                cursor.beginEditBlock()
                for change in changes:
                    cursor.setPosition(change.position)
                    cursor.setPosition(change.position + change.removed, QTextCursor.MoveMode.KeepAnchor)
                    cursor.insertText(change.text)
                cursor.endEditBlock()
            finally:
                self._applying = False
        if selection is not None:
            self.set_selection(*selection, reveal=False)
        self._update_view_state()

    def _change_view(self, change: Callable[[], Sequence[Change]]):
        """Fold or unfold: the cursor stays at its place in the file, and the line at the top of the viewport at the top."""
        top = self._top_line()
        changes = change()
        if not changes:
            return
        self._apply(changes)
        self.set_selection(self._anchor, self._cursor, reveal=False)
        if top is not None and self.view is not None:
            line, offset = top
            block = self.view.document.findBlockByNumber(self.folded.view_line(line))
            self.view.scroll_to(self._block_top(block) + offset)
        if len(changes) > 1:
            self._nudge_after_frame()
        self._update_view_state()
        self.foldableChanged.emit()

    def _top_line(self) -> Optional[Tuple[int, float]]:
        """:return: the file line at the top of the viewport, and how far the viewport is scrolled into it"""
        if self.view is None:
            return None
        top = self.view.viewport()[0]
        block = self.view.document.findBlock(self._hit(0, top + 1))
        return self.folded.file_line(block.blockNumber()), top - self._block_top(block)

    def _block_top(self, block) -> float:
        return self.view.document.documentLayout().blockBoundingRect(block).top()

    def _hit(self, x: float, y: float) -> int:
        """:return: the view position at a point of the text"""
        return self.view.document.documentLayout().hitTest(QPointF(x, y), Qt.HitTestAccuracy.FuzzyHit)

    def _on_contents_change(self, position: int, removed: int, added: int):
        if self._applying:
            return
        # Qt may report more than what changed (a whole block, a format change): keep only what differs
        old = self.folded.view_slice(position, position + removed)
        new = self._document_text(position, position + added)
        if old == new:
            return
        same = 0
        while same < min(len(old), len(new)) and old[same] == new[same]:
            same += 1
        tail = 0
        while tail < min(len(old), len(new)) - same and old[-1 - tail] == new[-1 - tail]:
            tail += 1
        correction = self.folded.edit_view(position + same, len(old) - same - tail, new[same : len(new) - tail])
        if correction is not None:
            # changing the document inside its own signal confuses the TextEdit: after it, before the next frame
            QTimer.singleShot(0, lambda: self._apply([correction], None))
            return
        self._after_edit()

    def _document_text(self, start: int, end: int) -> str:
        # Qt may count the paragraph separator after the last line in what it reports, which is no position of the text
        limit = self.view.document.characterCount() - 1
        cursor = QTextCursor(self.view.document)
        cursor.setPosition(min(start, limit))
        cursor.setPosition(min(end, limit), QTextCursor.MoveMode.KeepAnchor)
        return cursor.selectedText().replace(PARAGRAPH, "\n")

    def edit_file(self, edit: Optional[text_edits.TextEdit], merge: bool = False, amend: bool = False) -> bool:
        """
        Make an edit of the file (one step of the undo history), then select what it says. :return: whether it was one
        :param amend: a change of what the last step wrote, in that step (`FoldedText.edit_file`)
        """
        if edit is None:
            return False
        if not merge:
            self.folded.break_merge()
        change = self.folded.edit_file(edit.position, edit.removed, edit.text, amend=amend)
        self._apply([change])
        self.set_selection(edit.anchor, edit.cursor)
        if not merge:
            self.folded.break_merge()
        self._after_edit()
        return True

    def _after_edit(self):
        """The text changed by the user: the buffer follows, the problems are looked for soon."""
        self.buffer.set_text(self.folded.text)
        self.end_flash()
        self.hide_hover()
        if self.folded.folds:
            stale = self.folded.unfold_stale(self._fold_ranges().values())
            if stale:
                self._apply(stale)
        self._issue_timer.start()
        self._update_view_state()
        self.foldableChanged.emit()
        self.edited.emit()

    # --- the cursor ---

    def _on_cursor_moved(self):
        """The cursor of the item moved. It never stays inside a placeholder: it goes on to the edge in the direction it moved."""
        if self._applying or self.view is None:
            return
        anchor, position = self.view.selection()
        found = self.folded.placeholder_at(position)
        if found is not None:
            fold, start = found
            target = start + len(fold.placeholder) if position > self._last_view_cursor else start
            self._last_view_cursor = target
            self._applying = True
            try:
                self.view.select(anchor if anchor != position else target, target)
            finally:
                self._applying = False
            anchor, position = self.view.selection()
        if abs(position - self._last_view_cursor) != 1:
            self.folded.break_merge()
        self._last_view_cursor = position
        if anchor == position:
            self._anchor = self._cursor = self.folded.to_file(position, -1)
        else:
            start, end = self.folded.to_file_range(*sorted((anchor, position)))
            self._anchor, self._cursor = (start, end) if position > anchor else (end, start)
        self._after_cursor_moved()

    def _after_cursor_moved(self):
        self._update_cursor_marks()
        self._update_gutter()
        self._notify_object()
        self.cursorMoved.emit()

    def _on_focus_changed(self):
        self.folded.break_merge()
        if self.view is not None and not self.view.has_focus():
            self.hide_completion()

    @pyqtSlot()
    def ensure_cursor_visible(self):
        if self.view is None:
            return
        rect = self.view.rectangle(self.folded.to_view(self._cursor, -1))
        top, height, width = self.view.viewport()
        if rect.top() < top:
            self.view.scroll_to(rect.top())
        elif rect.bottom() > top + height:
            self.view.scroll_to(rect.bottom() - height)
        left = self.view.content_x()
        if rect.left() < left:
            self.view.scroll_x_to(rect.left())
        elif rect.right() > left + width:
            self.view.scroll_x_to(rect.right() - width + 8)

    def center_cursor(self):
        """Scroll so the cursor is in the middle of the view; a line that starts at the left shows from its start."""
        if self.view is None:
            return
        rect = self.view.rectangle(self.folded.to_view(self._cursor, -1))
        _, height, width = self.view.viewport()
        self.view.scroll_to(rect.center().y() - height / 2)
        self.view.scroll_x_to(0 if rect.right() < width / 2 else rect.right() - width / 2)

    # --- structure and objects ---

    def structure(self) -> TextStructure:
        """:return: the brackets and objects of the text as it is now"""
        if self._structure_text is not self.folded.text:
            self._structure.update(self.folded.text)
            self._structure_text = self.folded.text
        return self._structure

    def object_at_line(self, line: int) -> Optional[SourceObject]:
        """:return: the object that contains a line (from 1), None between objects (.jsonl only)"""
        return self.structure().object_at_line(line)

    def object_at_cursor(self) -> Optional[SourceObject]:
        return self.object_at_line(self.cursor_line_column[0])

    def objects(self) -> List[SourceObject]:
        """:return: the objects of the text (.jsonl only). Reads the whole text: for one line, use `object_at_line`."""
        if self._objects_text is not self.folded.text:
            self._objects = scan_objects(self.folded.text) if self.language == Language.JSONL else []
            self._objects_text = self.folded.text
        return self._objects

    def _notify_object(self):
        found = self.object_at_cursor()
        index = -1 if found is None else found.index
        if index != self._object_index:
            self._object_index = index
            self.cursorObjectChanged.emit(index)

    # --- folding ---

    def _fold_ranges(self) -> Dict[int, Tuple[int, int]]:
        """The objects that can be folded, by their first line; once per text (the gutter asks at every keystroke)"""
        text = self.text
        if self._fold_cache is None or self._fold_cache[0] is not text:
            self._fold_cache = (text, fold_ranges(text, self.structure().foldable()))
        return self._fold_cache[1]

    def _line_starts(self) -> List[int]:
        """:return: where the lines of the file start, once per text"""
        text = self.text
        if self._starts_cache is None or self._starts_cache[0] is not text:
            self._starts_cache = (text, line_starts(text))
        return self._starts_cache[1]

    def is_folded(self, line: int) -> bool:
        """Whether the object that starts at a line (from 1) is folded."""
        return self.folded.fold_at_line(line - 1) is not None

    def fold_starts(self) -> List[int]:
        """:return: the first lines (from 1) of the objects that can be folded"""
        return list(self._fold_ranges())

    @pyqtSlot(int, result=bool)
    def toggleFold(self, line: int) -> bool:
        """Fold or unfold the object that starts at a line (from 1; the gutter). :return: whether there is one"""
        return self.unfold(line) if self.is_folded(line) else self.fold(line)

    def fold(self, line: int) -> bool:
        found = self._fold_ranges().get(line)
        if found is None or self.is_folded(line):
            return found is not None
        start, end = found
        if any(start < position < end for position in self.selection):
            # the cursor doesn't stay hidden in the fold: it goes before its placeholder (as in IntelliJ)
            self.set_selection(start, reveal=False)
        self._change_view(lambda: self.folded.fold_all([found]))
        return True

    def unfold(self, line: int) -> bool:
        fold = self.folded.fold_at_line(line - 1)
        if fold is None:
            return False
        self._change_view(lambda: [self.folded.unfold(fold)])
        return True

    @pyqtSlot()
    def foldAtCursor(self):
        found = self.object_at_cursor()
        if found is not None and found.start_line in self._fold_ranges():
            if self.cursor_line_column[0] > found.start_line:
                self.set_selection(self.position_of(found.start_line, self.cursor_line_column[1] - 1), reveal=False)
            self.fold(found.start_line)

    @pyqtSlot()
    def unfoldAtCursor(self):
        found = self.object_at_cursor()
        if found is not None:
            self.unfold(found.start_line)

    @pyqtSlot()
    def foldAll(self):
        found = self.object_at_cursor()
        if found is not None and self.cursor_line_column[0] > found.start_line:
            self.set_selection(self.position_of(found.start_line), reveal=False)
        ranges = [found for found in self._fold_ranges().values() if not any(f.start == found[0] for f in self.folded.folds)]
        self._change_view(lambda: self.folded.fold_all(ranges))

    @pyqtSlot()
    def unfoldAll(self):
        self._change_view(self.folded.unfold_all)

    # --- undo ---

    @property
    def can_undo(self) -> bool:
        return self.folded.can_undo

    @property
    def can_redo(self) -> bool:
        return self.folded.can_redo

    @pyqtSlot()
    def undo(self):
        self._step(self.folded.undo())

    @pyqtSlot()
    def redo(self):
        self._step(self.folded.redo())

    def _step(self, result: Optional[Tuple[Change, int]]):
        if result is None:
            return
        change, view_cursor = result
        self._apply([change])
        position = self.folded.to_file(view_cursor, -1)
        self.set_selection(position)
        self._after_edit()

    # --- clipboard: ours, the view would copy the placeholders ---

    @pyqtSlot()
    def copy(self):
        text = self.selected_text()
        if text:
            QGuiApplication.clipboard().setText(text)

    @pyqtSlot()
    def cut(self):
        start, end = sorted(self.selection)
        if start == end:
            return
        self.copy()
        self.edit_file(text_edits.TextEdit(start, end - start, "", start, start))

    @pyqtSlot()
    def paste(self):
        text = QGuiApplication.clipboard().text()
        if not text:
            return
        start, end = sorted(self.selection)
        self.edit_file(text_edits.TextEdit(start, end - start, text, start + len(text), start + len(text)))

    def selection_clipboard_text(self) -> Optional[str]:
        """
        :return: what the selection clipboard (X11, Wayland: a middle click pastes it) should have instead of what the item
            put there, None if that is right. The item puts the view's text there, with the `…` of the folds in it.
        """
        start, end = sorted(self.selection)
        if self.view is None or start == end or not self.folded.folds_over(start, end):
            return None
        return self.text[start:end]

    def _on_selection_clipboard(self):
        clipboard = QGuiApplication.clipboard()
        if self.view is None or not self.view.has_focus():
            return
        text = self.selection_clipboard_text()
        if text is not None and clipboard.text(QClipboard.Mode.Selection) != text:
            clipboard.setText(text, QClipboard.Mode.Selection)

    def replace_text(self, text: str) -> bool:
        """Replace the text as one edit that can be undone (format, rename, replace all); the cursor stays on its line."""
        return self.edit_file(text_edits.replacement(self.text, text, self._cursor))

    # --- keys ---

    @pyqtSlot(int, int, str, result=bool)
    def key(self, key: int, modifiers: int, text: str) -> bool:
        """QML: a key pressed in the item (before it handles it). :return: whether it was handled here"""
        mods = Qt.KeyboardModifier(modifiers)
        control = bool(mods & Qt.KeyboardModifier.ControlModifier)
        alt = bool(mods & Qt.KeyboardModifier.AltModifier)
        shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
        if key not in (Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Alt, Qt.Key.Key_Meta, Qt.Key.Key_AltGr):
            self.end_flash()
            self.hide_hover()
        if self._completion is not None:
            if self._completion_key(key):
                return True
        anchor, cursor = self.selection
        if control and alt and key == Qt.Key.Key_L:
            self.format_document()
        elif key == Qt.Key.Key_F6 and shift:
            self.renameRequested.emit()
        elif control and key == Qt.Key.Key_Minus:
            self.foldAtCursor()
        elif control and key == Qt.Key.Key_Underscore:
            self.foldAll()
        elif control and key in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.unfoldAll() if alt else self.unfoldAtCursor()
        elif control and key == Qt.Key.Key_S:
            self.saveRequested.emit()
        elif control and key == Qt.Key.Key_F:
            self.findRequested.emit()
        elif control and key == Qt.Key.Key_Slash:
            self.edit_file(text_edits.comment_lines(self.text, anchor, cursor, self.language))
        elif control and key == Qt.Key.Key_D:
            self.duplicate_lines()
        elif control and key == Qt.Key.Key_Space:
            self.show_completion(force=True)
        elif control and key in (Qt.Key.Key_C, Qt.Key.Key_Insert) and not shift:
            self.copy()
        elif (control and key == Qt.Key.Key_X) or (shift and key == Qt.Key.Key_Delete):
            self.cut()
        elif (control and key == Qt.Key.Key_V) or (shift and key == Qt.Key.Key_Insert):
            self.paste()
        elif control and key == Qt.Key.Key_Z:
            self.redo() if shift else self.undo()
        elif control and key == Qt.Key.Key_Y:
            self.redo()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not control:
            self.edit_file(text_edits.new_line(self.text, anchor, cursor, self.language))
        elif key == Qt.Key.Key_Tab and not control:
            self.edit_file(text_edits.indent(self.text, anchor, cursor, True))
        elif key == Qt.Key.Key_Backtab:
            self.edit_file(text_edits.indent(self.text, anchor, cursor, False))
        elif key == Qt.Key.Key_Backspace and not mods and self.edit_file(text_edits.delete_pair(self.text, anchor, cursor)):
            pass
        elif text in text_edits.PAIRS.values() and not control and self._type_over(text):
            pass
        elif text in text_edits.PAIRS and not control and self.edit_file(
            text_edits.type_pair(self.text, anchor, cursor, text), merge=True
        ):
            pass
        else:
            return False
        return True

    @pyqtSlot(str, int)
    def typed(self, text: str, key: int = 0):
        """
        QML: the item took a key that wrote `text` (or deleted, `key`): the completion follows, after the item changed
        the text.
        """
        if text and (text.isalnum() or text in '_."{%'):
            # an open list follows what is typed, also one that Ctrl+Space opened
            self.show_completion(force=self._completion is not None)
        elif self._completion is None:
            return
        elif key in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete):
            # it follows what is left of the prefix, and closes once the prefix is gone
            self.show_completion()
        else:
            self.hide_completion()

    def _type_over(self, char: str) -> bool:
        found = text_edits.type_over(self.text, *self.selection, char)
        if found is None:
            return False
        self.set_selection(found)
        return True

    def duplicate_lines(self):
        self.edit_file(text_edits.duplicate_lines(self.text, *self.selection))

    @pyqtSlot()
    def formatDocument(self):
        self.format_document()

    def format_document(self) -> bool:
        """Indent the lines by their depth and clean the line ends. :return: whether the text changed"""
        return self.replace_text(format_text(self.text, self.language))

    @property
    def object_id(self) -> Optional[int]:
        """:return: the id of the object at the cursor, None if there is none or it is not a plain number"""
        return id_at_line(self.text, self.cursor_line_column[0])

    def rename_id(self, new_id: int) -> Optional[str]:
        """Change the id of the object at the cursor, and the `parentid` of its children. :return: why not, None if done"""
        try:
            renamed = rename_object_id(self.text, self.cursor_line_column[0], new_id)
        except ValueError as ex:
            return str(ex)
        self.replace_text(renamed.text)
        return None

    # --- issues, markers, hints ---

    @property
    def issues(self) -> List[SourceIssue]:
        return list(self._text_markers)

    @pyqtSlot()
    def update_issues(self):
        """Look at the text for problems now (otherwise a moment after the last edit)."""
        self._issue_timer.stop()
        text, language = self.text, self.language
        self._issues_of = text

        def __found(issues: List[SourceIssue]):
            # a text changed meanwhile is looked at again after the edit (`_issue_timer`)
            if sip.isdeleted(self) or self.text is not text:
                return
            self._text_markers = issues
            self._update_view_state()
            self.issuesChanged.emit()

        def __failed(ex: Exception):
            log.exception("Looking for problems in %s failed", self.buffer.path, exc_info=ex)

        self._background(lambda: find_source_issues(text, language), __found, __failed)

    def set_app_markers(self, markers: List[SourceIssue]):
        """Problems found by the app for the objects of this file (e.g. one is outside of the screen)."""
        if list(markers) != self._app_markers:
            self._app_markers = list(markers)
            self._update_view_state()

    @property
    def app_markers(self) -> List[SourceIssue]:
        return list(self._app_markers)

    def set_hints(self, hints: List[SourceIssue]):
        """Things worth knowing about lines that are no problems (a variable that is not used): dimmed, explained on hover."""
        if list(hints) == self._hints:
            return
        lines = {hint.line for hint in self._hints} | {hint.line for hint in hints}
        self._hints = list(hints)
        if self.highlighter is not None and self.view is not None:
            for line in sorted(lines):
                block = self.view.document.findBlockByNumber(self.folded.view_line(line - 1))
                if block.isValid():
                    self.highlighter.rehighlightBlock(block)

    def hints_at(self, line: int) -> List[SourceIssue]:
        return [hint for hint in self._hints if hint.line == line]

    def markers_at(self, line: int) -> List[SourceIssue]:
        return [marker for marker in self._text_markers + self._app_markers if marker.line == line]

    # --- search ---

    def set_search(self, query: SearchQuery) -> bool:
        """Mark all matches of a text (an empty one clears the marks). :return: whether the search is valid"""
        search = Search(query)
        self._search = search if search.active else None
        self._update_marks()
        return search.valid

    def search_matches(self) -> List[Tuple[int, int]]:
        return [] if self._search is None else self._search.matches(self.text)

    def find_next(self, forward: bool = True) -> bool:
        """Select the next (or previous) match after the cursor, wrapping around. :return: whether there is one"""
        if self._search is None:
            return False
        start, end = sorted(self.selection)
        found = self._search.next_match(self.text, start, end, forward)
        if found is None:
            return False
        self.set_selection(found[0], found[1], center=True)
        return True

    def replace_current(self, replacement: str) -> bool:
        """Replace the selected match (if the selection is one), then select the next. :return: whether it replaced"""
        start, end = sorted(self.selection)
        match = None if self._search is None else self._search.match_of(self.text, start, end)
        if match is None:
            self.find_next()
            return False
        new = expand(replacement, match)
        self.edit_file(text_edits.TextEdit(start, end - start, new, start + len(new), start + len(new)))
        self.find_next()
        return True

    def replace_all(self, replacement: str) -> int:
        """:return: how many matches were replaced (one step to undo)"""
        if self._search is None:
            return 0
        text, count = self._search.replace_all(self.text, replacement)
        self.replace_text(text)
        return count

    # --- flash ---

    @property
    def flashed_lines(self) -> Optional[Tuple[int, int]]:
        """:return: the lines (first, last, from 1) that are highlighted for a moment, None if none are"""
        return self._flash

    def flash_lines(self, first: int, last: int, duration_ms: int = FLASH_MS):
        """Highlight lines for a moment, e.g. those of the object selected in the preview; typing or a click ends it."""
        self._flash = (first, last)
        self._flash_timer.start(duration_ms)
        self._update_marks()

    @pyqtSlot()
    def end_flash(self):
        if self._flash is None:
            return
        self._flash = None
        self._flash_timer.stop()
        self._update_marks()

    # --- values of templates ---

    def set_value_source(self, variable_value: Callable[[str], Any], render_text: Callable[[str], Optional[str]]):
        """What the variables and templates of the text are: for the hover card, the values after the lines and the swatches."""
        self._variable_value = variable_value
        self._render_text = render_text
        self.refresh_values()

    def refresh_values(self):
        """The variables changed: show the values again."""
        self._rendered.clear()
        self._values.clear()
        self._line_colors.clear()
        self._update_gutter()
        self._update_marks()

    def set_show_values(self, show: bool):
        """Show what the templates of a line render to after the line."""
        if show != self._show_values:
            self._show_values = show
            self._update_marks()

    def set_show_whitespace(self, show: bool):
        self._show_whitespace = show
        if self.view is None:
            return
        document = self.view.document
        option = document.defaultTextOption()
        flags = option.flags()
        option.setFlags(flags | QTextOption.Flag.ShowTabsAndSpaces if show else flags & ~QTextOption.Flag.ShowTabsAndSpaces)
        document.setDefaultTextOption(option)

    def _render(self, text: str) -> Optional[str]:
        if text not in self._rendered:
            self._rendered[text] = None if self._render_text is None else self._render_text(text)
        return self._rendered[text]

    def values_of(self, line: str) -> List[str]:
        """:return: what the templates of a line render to"""
        if "{{" not in line or self._render_text is None:
            return []
        if line not in self._values:
            self._values[line] = line_values(line, self._render)
        return self._values[line]

    def colors_of(self, line: str) -> List[str]:
        """:return: the colors of a line (`#aarrggbb`), for its swatch"""
        if line not in self._line_colors:
            colors = line_colors(line, self.language, None if self._render_text is None else self._render)
            self._line_colors[line] = [
                QColor(argb.red, argb.green, argb.blue, argb.alpha).name(QColor.NameFormat.HexArgb) for argb in colors
            ]
        return self._line_colors[line]

    def help_of_variable(self, line: str, column: int) -> Optional[PropertyHelp]:
        if self._variable_value is None:
            return None
        return variable_help(line, column, self._variable_value, self._render_text)

    # --- links ---

    def set_definition_finder(self, finder: Callable[[str], Optional[Definition]]):
        """Where a variable of a template is defined: only the parts of variables that are found can be Ctrl+clicked."""
        self._find_definition = finder

    def link_at(self, position: int) -> Optional[Tuple[int, Link]]:
        """:return: the file line (from 0) and the reference at a position of the file"""
        line_number = self.text.count("\n", 0, position)
        start = self.text.rfind("\n", 0, position) + 1
        end = self.text.find("\n", position)
        line = self.text[start : len(self.text) if end < 0 else end]
        column = position - start
        link = link_at(line, column, self.language)
        if link is None and self.language == Language.YAML:
            key = key_at(self.text, line_number + 1, column)
            link = None if key is None else Link(key.start, key.end, key.name, kind="usages")
        elif link is None and self.language != Language.TEXT:
            part = part_at(line, column)
            if part is not None and self._find_definition(part.name) is not None:
                link = Link(part.start, part.end, part.name, kind="variable")
        return None if link is None else (line_number, link)

    def _file_position_at(self, x: float, y: float) -> int:
        return self.folded.to_file(self._hit(x, y), -1)

    @pyqtSlot(float, float, bool)
    def mouseMoved(self, x: float, y: float, control: bool):
        """QML: the mouse moved over the text (in its coordinates); with Ctrl the reference under it is underlined."""
        if self.view is None:
            return
        found = self.link_at(self._file_position_at(x, y)) if control else None
        if found != self._hover_link:
            self._hover_link = found
            self._update_marks()
            self.linkChanged.emit()
        self._mouse = QPointF(x, y)
        if self._hover["shown"] and self._hover_area.contains(self._mouse):
            self.grace_timer.stop()
        else:
            self._hover_timer.start()
            if self._hover["shown"]:
                self.grace_timer.start()

    @pyqtProperty(bool, notify=linkChanged)
    def overLink(self) -> bool:
        """Whether the mouse is on a reference with Ctrl pressed (QML shows the pointing hand)."""
        return self._hover_link is not None

    @pyqtSlot()
    def controlReleased(self):
        if self._hover_link is not None:
            self._hover_link = None
            self._update_marks()
            self.linkChanged.emit()

    @pyqtSlot()
    def mouseLeft(self):
        self._hover_timer.stop()
        if self._hover["shown"]:
            self.grace_timer.start()

    @pyqtSlot()
    def mousePressed(self):
        """QML: a press in the text: a flash and the card are in the way."""
        self.end_flash()
        self.hide_hover()
        self.hide_completion()

    # --- dragging text (the TextEdit of QML can't: `FileEditorView.qml` drags, these do the rest) ---

    @pyqtSlot(float, float, result=bool)
    def overSelection(self, x: float, y: float) -> bool:
        """QML: whether a point of the text is over a character of the selection (a press there drags it)."""
        start, end = sorted(self.selection)
        if self.view is None or start == end:
            return False
        position = self._hit(x, y)
        rect = self.view.rectangle(position)
        if not rect.top() <= y < rect.bottom():
            return False
        char = position if x >= rect.left() else position - 1
        view_start, view_end = self.folded.to_view_range(start, end)
        return view_start <= char < view_end

    @pyqtSlot(float, float, result=QRectF)
    def dropCaret(self, x: float, y: float) -> QRectF:
        """QML: where dragged text would go if it were dropped at a point of the text: the rectangle of a cursor there."""
        return QRectF() if self.view is None else self.view.rectangle(self._hit(x, y))

    @pyqtSlot(float, float, bool)
    def dropSelection(self, x: float, y: float, copy: bool):
        """QML: the selection was dragged to a point of the text: it moves there (a copy with Ctrl), one step of the undo."""
        if self.view is None:
            return
        to = self.folded.to_file(self._hit(x, y))
        self.edit_file(text_edits.move_selection(self.text, *self.selection, to, copy))

    @pyqtSlot(float, float)
    def placeCursor(self, x: float, y: float):
        """QML: a click on the selection without dragging it: the cursor goes there, as a click elsewhere does."""
        if self.view is not None:
            self.set_selection(self.folded.to_file(self._hit(x, y)))

    @pyqtSlot(float, float, result=bool)
    def clicked(self, x: float, y: float) -> bool:
        """
        QML: a click in the text (without a modifier). On the placeholder of a fold it unfolds it (as in IntelliJ), the cursor
        at the start of what was folded. :return: whether it was on one
        """
        if self.view is None or not self.folded.folds:
            return False
        position = self._hit(x, y)
        rect = self.view.rectangle(position)
        if not rect.top() <= y < rect.bottom():
            return False
        # the character under the point: after the cursor position the hit found, or before it
        char = position if x >= rect.left() else position - 1
        fold = self.folded.placeholder_of_char(char)
        if fold is None:
            return False
        start = fold.start
        self._change_view(lambda: [self.folded.unfold(fold)])
        self.set_selection(start)
        return True

    @pyqtSlot(float, float, result=bool)
    def ctrlClicked(self, x: float, y: float) -> bool:
        """QML: Ctrl+click in the text: follow the reference there. :return: whether there was one"""
        if self.view is None:
            return False
        position = self._file_position_at(x, y)
        color = self.color_at(position)
        if color is not None and self.edit_color(*color):
            return True
        found = self.link_at(position)
        if found is None:
            return False
        link = found[1]
        if link.kind == "usages":
            self.usagesRequested.emit(link.target, x, y)
        elif link.kind == "include":
            self.includeRequested.emit(link.target)
        elif link.kind == "variable":
            self.definitionRequested.emit(link.target)
        else:
            self.linkRequested.emit(link.target)
        return True

    # --- the color picker ---

    def color_at(self, position: int) -> Optional[Tuple[int, int]]:
        """:return: the range in the file of the color string (with its quotes) at a position of the file"""
        start = self.text.rfind("\n", 0, position) + 1
        end = self.text.find("\n", position)
        line = self.text[start : len(self.text) if end < 0 else end]
        column = position - start
        for token in tokenize_line(line, self.language):
            if token.kind == TokenKind.COLOR and token.start <= column < token.end:
                return start + token.start, start + token.end
        return None

    @pyqtSlot(float, float, result="QVariantMap")
    def menuAt(self, x: float, y: float) -> Dict[str, Any]:
        """QML: what the context menu offers at a point of the text: `canUndo`, `canRedo`, `color` (a color string is there)."""
        color = self.view is not None and self.color_at(self._file_position_at(x, y)) is not None
        return {"canUndo": self.can_undo, "canRedo": self.can_redo, "color": color, "x": x, "y": y}

    @pyqtSlot(float, float)
    def editColorAt(self, x: float, y: float):
        """QML: "Edit color…" of the context menu: the color picker for the color string at a point of the text."""
        found = None if self.view is None else self.color_at(self._file_position_at(x, y))
        if found is not None:
            self.edit_color(*found)

    @pyqtProperty("QVariantMap", notify=colorEditChanged)
    def colorEdit(self) -> Dict[str, Any]:
        """The color string the picker changes: `shown`, its place (`x`, `y`, `width`, `height`, in the text), `text`."""
        return self._color_state

    def edit_color(self, start: int, end: int) -> bool:
        """Open the color picker for the color string (with its quotes) at a range of the file. :return: whether it is one"""
        text = self.text[start:end]
        if self.view is None or parse_color(text[1:-1]) is None:
            return False
        self.hide_hover()
        self.hide_completion()
        self._color_edit = (start, end, False)
        rects = self._rects(*self.folded.to_view_range(start, end))
        area = rects[0] if rects else self.view.rectangle(self.folded.to_view(start, -1))
        self._color_state = {
            "shown": True,
            "x": round(area.left()),
            "y": round(area.top()),
            "width": max(round(area.width()), 1),
            "height": round(area.height()),
            "text": text[1:-1],
        }
        self.colorEditChanged.emit()
        self.colorPickerRequested.emit()
        return True

    @pyqtSlot(str)
    def pickColor(self, color: str):
        """QML: the picker changed the color: it goes into the text, the changes while it is open as one step to undo."""
        if self._color_edit is None:
            return
        start, end, started = self._color_edit
        quote = self.text[start]
        new = f"{quote}{color}{quote}"
        self.edit_file(text_edits.TextEdit(start, end - start, new, start, start), amend=started)
        self._color_edit = (start, start + len(new), True)
        self._color_state = {**self._color_state, "text": color}
        self.colorEditChanged.emit()

    @pyqtSlot()
    def endColorEdit(self):
        """QML: the picker closed (or the text was replaced: the picker closes)."""
        if self._color_edit is None:
            return
        self._color_edit = None
        self.folded.break_merge()
        self._color_state = dict(NO_COLOR_EDIT)
        self.colorEditChanged.emit()

    # --- the card of the hover ---

    @pyqtProperty("QVariantMap", notify=hoverChanged)
    def hover(self) -> Dict[str, Any]:
        """The card: `shown`, the area it is about (`x`, `y`, `height`, in the text), `issues` and `help`."""
        return self._hover

    def card_content_at(self, position: int) -> CardContent:
        """:return: the problems of the line and the explanation of the property at a position of the file"""
        line_number = self.text.count("\n", 0, position) + 1
        start = self.text.rfind("\n", 0, position) + 1
        end = self.text.find("\n", position)
        line = self.text[start : len(self.text) if end < 0 else end]
        issues = self.markers_at(line_number) + self.hints_at(line_number)
        return card_content(
            self.language,
            self.text,
            line,
            line_number,
            position - start,
            issues,
            self.object_at_line,
            self.help_of_variable,
        )

    def _show_hover(self):
        if self.view is None:
            return
        view_position = self._hit(self._mouse.x(), self._mouse.y())
        if self.folded.placeholder_at(view_position) is not None:
            return
        position = self.folded.to_file(view_position, -1)
        content = self.card_content_at(position)
        if content.is_empty():
            self.grace_timer.start()
            return
        line_start = self.text.rfind("\n", 0, position) + 1
        end = self.text.find("\n", position)
        line = self.text[line_start : len(self.text) if end < 0 else end]
        if content.help is None:
            # an issue: the card is about the line
            area_start, area_end = line_start, line_start + len(line)
        else:
            first, last = word_at(line, position - line_start)
            area_start, area_end = line_start + first, line_start + last
        left = self.view.rectangle(self.folded.to_view(area_start, -1))
        right = self.view.rectangle(self.folded.to_view(area_end, +1))
        if content.help is None:
            area = QRectF(0, left.top(), self.view.viewport()[2] + self.view.content_x(), left.height())
        else:
            area = QRectF(left.left(), left.top(), max(right.left() - left.left(), 1), left.height())
        key = (area.left(), area.top(), area.right())
        self.grace_timer.stop()
        if self._hover["shown"] and self._hover_key == key:
            return
        self._hover_key = key
        self._hover_area = area
        self._hover = {
            "shown": True,
            "x": round(area.left()),
            "y": round(area.top()),
            "height": round(area.height()),
            "issues": [
                # a hint (an unused variable) is no warning: the card shows it muted, as the widget editor
                {"severity": Severity(severity).value, "text": message}
                for severity, message in content.issues
            ],
            "help": _help_dict(content.help),
            "interactive": True,
        }
        self.hoverChanged.emit()

    @pyqtSlot()
    def cardEntered(self):
        """QML: the mouse is on the card: it stays, so its text can be selected."""
        self.grace_timer.stop()

    @pyqtSlot()
    def cardLeft(self):
        self.grace_timer.start()

    @pyqtSlot()
    def hide_hover(self):
        self._hover_timer.stop()
        self.grace_timer.stop()
        self._hover_area = QRectF()
        self._hover_key = None
        if self._hover["shown"]:
            self._hover = dict(NO_HOVER)
            self.hoverChanged.emit()

    # --- the completion ---

    @pyqtProperty("QVariantMap", notify=completionChanged)
    def completion(self) -> Dict[str, Any]:
        """The list: `shown`, `words`, `current`, where the cursor is (`x`, `y`, `height`) and `help` of the current word."""
        return self._completion_state

    def show_completion(self, force: bool = False):
        line, column = self._line_and_column()
        number = self.cursor_line_column[0]
        found = completion_at(
            line,
            column,
            self.language,
            None if self.language == Language.CMD else self.object_at_line(number),
            number,
            self.sources,
            force,
        )
        if found is None:
            self.hide_completion()
            return
        self._completion = found
        self._set_completion_state(0)

    def _set_completion_state(self, current: int):
        found = self._completion
        rect = QRectF() if self.view is None else self.view.rectangle(self.folded.to_view(self._cursor, -1))
        self._completion_state = {
            "shown": True,
            "words": list(found.words),
            "current": current,
            "x": round(rect.left()),
            "y": round(rect.top()),
            "height": round(rect.height()),
            "help": _help_dict(help_of(found, found.words[current])),
        }
        self.completionChanged.emit()

    @pyqtSlot(int)
    def setCompletionIndex(self, index: int):
        if self._completion is not None and 0 <= index < len(self._completion.words):
            self._set_completion_state(index)

    @pyqtSlot()
    def hide_completion(self):
        if self._completion is None:
            return
        self._completion = None
        self._completion_state = dict(NO_COMPLETION)
        self.completionChanged.emit()

    @pyqtSlot(int)
    def chooseCompletion(self, index: int):
        """Write the word of the list at `index` (Enter, Tab or a click)."""
        found = self._completion
        if found is None or not 0 <= index < len(found.words):
            return
        self.hide_completion()
        line, column = self._line_and_column()
        line_start = self._cursor - column
        chosen = choose(found, line, column, found.words[index])
        insertion = chosen.insertion
        self.edit_file(
            text_edits.TextEdit(
                line_start + insertion.start,
                insertion.end - insertion.start,
                insertion.text,
                line_start + insertion.cursor,
                line_start + insertion.cursor,
            )
        )
        if chosen.again:
            # the values of the property right away
            self.show_completion(force=True)

    def _completion_key(self, key: int) -> bool:
        current = self._completion_state["current"]
        count = len(self._completion.words)
        if key == Qt.Key.Key_Down:
            self._set_completion_state((current + 1) % count)
        elif key == Qt.Key.Key_Up:
            self._set_completion_state((current - 1) % count)
        elif key == Qt.Key.Key_PageDown:
            self._set_completion_state(min(current + 8, count - 1))
        elif key == Qt.Key.Key_PageUp:
            self._set_completion_state(max(current - 8, 0))
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Tab):
            self.chooseCompletion(current)
        elif key in (Qt.Key.Key_Escape, Qt.Key.Key_Backtab):
            # Shift+Tab closes the list, it doesn't indent the line
            self.hide_completion()
        else:
            return False
        return True

    def _line_and_column(self) -> Tuple[str, int]:
        start = self.text.rfind("\n", 0, self._cursor) + 1
        end = self.text.find("\n", self._cursor)
        return self.text[start : len(self.text) if end < 0 else end], self._cursor - start

    # --- what QML draws: the gutter and the marks ---

    @pyqtProperty("QVariantList", notify=gutterChanged)
    def gutter(self) -> List[Dict[str, Any]]:
        """
        The visible lines: `number` (of the file), `line` (from 1), `y`, `height` (in the text), `current`, `fold` ("" |
        "open" | "folded"), `severity` ("" | "warning" | "error") and `swatch` (the colors of the line).
        """
        return self._gutter

    @pyqtProperty("QVariantList", notify=marksChanged)
    def marks(self) -> List[Dict[str, Any]]:
        """
        What is drawn on the visible text: `kind` (`match`, `flash`, `error`, `warning`, `link`, `values`), `x`, `y`, `width`,
        `height` (in the text) and `text` (the values after a line).
        """
        return self._marks

    @pyqtProperty("QVariantList", notify=cursorMarksChanged)
    def cursorMarks(self) -> List[Dict[str, Any]]:
        """What follows the cursor: the line of the cursor (`line`) and the matching brackets (`bracket`), as `marks`."""
        return self._cursor_marks

    def _on_scrolled(self):
        self._update_gutter()
        self._update_marks()
        if self._hover["shown"]:
            self.hide_hover()

    def _on_layout_changed(self):
        self._update_view_state()

    def _schedule(self, part: str):
        """
        Work out a part of what QML draws (`gutter`, `marks`, `cursor_marks`): in a window once after what happens now (a
        keystroke changes the text, the cursor and the layout, each would do it again), without one (tests) at once.
        """
        if not isinstance(self.view, ItemView):
            getattr(self, f"_compute_{part}")()
            return
        if not self._pending:
            QTimer.singleShot(0, self._compute_pending)
        self._pending.add(part)

    def _compute_pending(self):
        pending, self._pending = self._pending, set()
        if sip.isdeleted(self):
            return
        for part in ("gutter", "marks", "cursor_marks"):
            if part in pending:
                getattr(self, f"_compute_{part}")()

    def _update_view_state(self):
        self._update_gutter()
        self._update_marks()
        self._update_cursor_marks()

    def _visible_blocks(self):
        """The blocks of the view that are visible, with their rectangles."""
        if self.view is None:
            return
        document = self.view.document
        layout = document.documentLayout()
        top, height, _ = self.view.viewport()
        block = document.findBlock(self._hit(0, top))
        while block.isValid():
            rect = layout.blockBoundingRect(block)
            if rect.top() > top + height:
                break
            if rect.bottom() >= top:
                yield block, rect
            block = block.next()

    def _update_gutter(self):
        self._schedule("gutter")

    def _compute_gutter(self):
        if self.view is None:
            return
        folds = self._fold_ranges() if self.language == Language.JSONL else {}
        current = self.cursor_line_column[0] - 1
        rows = []
        for block, rect in self._visible_blocks():
            line = self.folded.file_line(block.blockNumber())
            markers = self.markers_at(line + 1)
            fold = "folded" if self.folded.fold_at_line(line) is not None else "open" if line + 1 in folds else ""
            rows.append(
                {
                    "line": line + 1,
                    "y": round(rect.top()),
                    "height": round(rect.height()),
                    "current": line == current,
                    "fold": fold,
                    "severity": _severity(markers),
                    "swatch": self.colors_of(block.text())[:SWATCH_COLORS],
                }
            )
        if rows != self._gutter:
            self._gutter = rows
            self.gutterChanged.emit()

    def _rects(self, start: int, end: int) -> List[QRectF]:
        """:return: the rectangles of a range of the view, one per line of the layout it covers"""
        document = self.view.document
        result = []
        block = document.findBlock(start)
        layout = document.documentLayout()
        while block.isValid() and block.position() <= end:
            text_layout = block.layout()
            top = layout.blockBoundingRect(block).top()
            first = max(start - block.position(), 0)
            last = min(end - block.position(), block.length() - 1)
            for index in range(text_layout.lineCount()):
                line = text_layout.lineAt(index)
                line_start, line_end = line.textStart(), line.textStart() + line.textLength()
                left, right = max(first, line_start), min(last, line_end)
                if left > right or (left == right and first != last):
                    continue
                x1, _ = line.cursorToX(left)
                x2, _ = line.cursorToX(right)
                result.append(QRectF(x1, top + line.y(), max(x2 - x1, 1), line.height()))
            block = block.next()
        return result

    def _visible_view_range(self) -> Tuple[int, int]:
        blocks = list(self._visible_blocks())
        if not blocks:
            return 0, 0
        return blocks[0][0].position(), blocks[-1][0].position() + blocks[-1][0].length()

    def _mark(self, kind: str, rect: QRectF, text: str = "") -> Dict[str, Any]:
        return {
            "kind": kind,
            "x": round(rect.left()),
            "y": round(rect.top()),
            "width": max(round(rect.width()), 1),
            "height": round(rect.height()),
            "text": text,
        }

    def _update_marks(self):
        self._schedule("marks")

    def _compute_marks(self):
        if self.view is None:
            return
        view_start, view_end = self._visible_view_range()
        file_start, file_end = self.folded.to_file(view_start, -1), self.folded.to_file(view_end, +1)
        width = self.view.viewport()[2] + self.view.content_x()
        marks = []
        if self._flash is not None:
            first, last = self._flash
            for line in range(first, last + 1):
                start = self.position_of(line)
                if not file_start <= start <= file_end:
                    continue
                for rect in self._rects(*self.folded.to_view_range(start, start)):
                    marks.append(self._mark("flash", QRectF(0, rect.top(), width, rect.height())))
        if self._search is not None:
            for start, end in self._search.matches(self.text):
                if end < file_start or start > file_end:
                    continue
                for rect in self._rects(*self.folded.to_view_range(start, end)):
                    marks.append(self._mark("match", rect))
        line_starts = None
        for marker in self._text_markers + self._app_markers:
            if line_starts is None:
                line_starts = self._line_starts()
            if not 1 <= marker.line <= len(line_starts):
                continue
            line_start = line_starts[marker.line - 1]
            line_end = line_starts[marker.line] - 1 if marker.line < len(line_starts) else len(self.text)
            start = line_start + min(marker.column, max(line_end - line_start, 0))
            end = min(start + max(marker.length, 1), line_end) if marker.length > 1 else min(start + 1, line_end)
            if end < file_start or start > file_end:
                continue
            kind = "error" if marker.severity == Severity.ERROR else "warning"
            for rect in self._rects(*self.folded.to_view_range(start, max(end, start))):
                marks.append(self._mark(kind, rect))
        if self._hover_link is not None:
            line, link = self._hover_link
            start = self.position_of(line + 1)
            for rect in self._rects(*self.folded.to_view_range(start + link.start, start + link.end)):
                marks.append(self._mark("link", rect))
        if self._show_values and self._render_text is not None and self.language == Language.JSONL:
            for block, rect in self._visible_blocks():
                values = self.values_of(block.text())
                if values:
                    end = self._rects(block.position() + block.length() - 1, block.position() + block.length() - 1)
                    x = end[0].left() if end else 0
                    marks.append(self._mark("values", QRectF(x, rect.top(), 1, rect.height()), "= " + " · ".join(values)))
        if marks != self._marks:
            self._marks = marks
            self.marksChanged.emit()

    def _update_cursor_marks(self):
        self._schedule("cursor_marks")

    def _compute_cursor_marks(self):
        if self.view is None:
            return
        marks = []
        view_cursor = self.folded.to_view(self._cursor, -1)
        block = self.view.document.findBlock(view_cursor)
        if block.isValid():
            rect = self.view.document.documentLayout().blockBoundingRect(block)
            width = self.view.viewport()[2] + self.view.content_x()
            marks.append(self._mark("line", QRectF(0, rect.top(), width, rect.height())))
        for position in self._matching_brackets():
            view = self.folded.to_view(position, -1)
            for rect in self._rects(view, view + 1):
                marks.append(self._mark("bracket", rect))
        if marks != self._cursor_marks:
            self._cursor_marks = marks
            self.cursorMarksChanged.emit()

    def _matching_brackets(self) -> List[int]:
        """:return: the positions in the file of the bracket at the cursor and its partner"""
        if self._anchor != self._cursor or self.language == Language.TEXT:
            return []
        line_start = self.text.rfind("\n", 0, self._cursor) + 1
        number = self.text.count("\n", 0, self._cursor)
        line_end = self.text.find("\n", self._cursor)
        text = self.text[line_start : len(self.text) if line_end < 0 else line_end]
        column = self._cursor - line_start
        for candidate in (column, column - 1):
            if 0 <= candidate < len(text) and text[candidate] in "{}[]":
                found = self.structure().matching_bracket(number, candidate)
                if found is None:
                    return []
                partner = self.position_of(found[0] + 1, found[1])
                if self.folded.folds_over(partner, partner + 1):
                    return []
                return [line_start + candidate, partner]
        return []

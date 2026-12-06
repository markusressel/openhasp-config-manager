"""
The Page JSONL view (`app.properties.pageJsonl`): the objects of the page of the active tab as they are rendered, one line
each (port of the widget window's `jsonl_preview.py`). The lines of the selected objects are marked, those of the other
files dimmed (`EditorState.jsonl_dimmed_component`: the file highlighted in the Files tree, or else the file of the
selected object).

For QML: `rows`, a row per line (highlighted in the colors of the theme QML says, `setDark`, and its marks), the
`firstSelected` line to scroll to, and `text` (plain, what *Copy* puts on the clipboard).
"""

import html
from typing import TYPE_CHECKING, Dict, List, Optional

from orjson import orjson
from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication

from openhasp_config_manager.gui.domain.inspector import sorted_page_objects
from openhasp_config_manager.gui.domain.source.syntax import JsonlState, TokenKind, tokenize_jsonl
from openhasp_config_manager.gui.quick.models import KeyedListModel
from openhasp_config_manager.gui.quick.shared.editor_state import EditorState
from openhasp_config_manager.gui.quick.shared.follow import ActiveEditor

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App

# The colors of the syntax, (dark theme, light theme): those of the widget window's text editor
# (`code_editor/highlighter.py`). They belong into the tokens once the code editor of Qt Quick has them.
_SYNTAX_COLORS = {
    TokenKind.SYMBOL: ("#FFD700", "#795E26"),
    TokenKind.KEY: ("#9CDCFE", "#0451A5"),
    TokenKind.STRING: ("#CE9178", "#A31515"),
    TokenKind.NUMBER: ("#B5CEA8", "#098658"),
    TokenKind.CONSTANT: ("#569CD6", "#0000FF"),
    TokenKind.COMMENT: ("#6A9955", "#008000"),
    TokenKind.TEMPLATE: ("#C586C0", "#AF00DB"),
    TokenKind.PLACEHOLDER: ("#4EC9B0", "#267F99"),
    TokenKind.COMMAND: ("#569CD6", "#0000FF"),
    TokenKind.ARGUMENT: ("#CE9178", "#A31515"),
    TokenKind.DIRECTIVE: ("#4EC9B0", "#267F99"),
    TokenKind.COLOR: ("#CE9178", "#A31515"),
}


def highlighted(lines: List[str], dark: bool) -> List[str]:
    """The lines as rich text, each part in the color of its kind of syntax."""
    state = JsonlState()
    result = []
    for line in lines:
        tokens, state = tokenize_jsonl(line, state)
        at = 0
        out = []
        for token in tokens:
            out.append(html.escape(line[at : token.start]))
            color = _SYNTAX_COLORS[token.kind][0 if dark else 1]
            out.append(f'<span style="color: {color};">{html.escape(token.text(line))}</span>')
            at = token.end
        out.append(html.escape(line[at:]))
        result.append("".join(out))
    return result


class PageJsonl(QObject):
    """See the module."""

    linesChanged = pyqtSignal()
    firstSelectedChanged = pyqtSignal()

    def __init__(self, app: "App", parent: Optional[QObject] = None):
        super().__init__(parent)
        self.app = app
        self._dark = True
        # the objects in the order of the lines
        self._objects: List[Dict] = []
        self._lines: List[str] = []
        self._html: List[str] = []
        self._rows = KeyedListModel(self)
        self._first_selected = -1
        self._follow = ActiveEditor(
            app.tabs,
            [("objectsChanged", self._update_objects), ("pageChanged", self._update_objects)]
            + [(signal, self._update_marks) for signal in ("selectionChanged", "dimmingChanged")],
            parent=self,
        )

    @property
    def editor(self) -> EditorState:
        return self.app.tabs.editor

    def stop(self):
        self._follow.stop()

    def _update_objects(self, *_):
        editor = self.editor
        objects = sorted_page_objects(editor.page_objects) if editor.session is not None else []
        self._objects = objects
        lines = [orjson.dumps(obj).decode() for obj in objects]
        if lines != self._lines:
            self._lines = lines
            self._html = highlighted(lines, self._dark)
            self.linesChanged.emit()
        self._update_marks()

    def _update_marks(self, *_):
        editor = self.editor
        page_objects = editor.page_objects if editor.session is not None else []
        shown = {id(obj) for obj in page_objects}
        if len(page_objects) != len(self._objects) or any(id(obj) not in shown for obj in self._objects):
            # the page changed and says so after the selection (e.g. objects were removed): the lines first
            self._update_objects()
            return
        rows = []
        first = -1
        for index, obj in enumerate(self._objects):
            selected = editor.session is not None and any(obj is other for other in editor.selected)
            dimmed = editor.session is not None and editor.jsonl_dimmed_component is not None and editor.is_jsonl_dimmed(obj)
            if selected and first < 0:
                first = index
            rows.append((str(index), {"html": self._html[index], "selected": selected, "dimmed": dimmed}))
        # a line keeps its row (by its number): only its text or marks change, the view keeps its place
        self._rows.show(rows)
        if first != self._first_selected:
            self._first_selected = first
            self.firstSelectedChanged.emit()

    @property
    def lines(self) -> List[str]:
        return list(self._lines)

    @property
    def dimmed_lines(self) -> List[int]:
        return [index for index, (_key, row) in enumerate(self._rows.rows) if row["dimmed"]]

    @property
    def selected_lines(self) -> List[int]:
        return [index for index, (_key, row) in enumerate(self._rows.rows) if row["selected"]]

    @pyqtProperty(QObject, constant=True)
    def rows(self) -> KeyedListModel:
        """A row per line: `html` (the line, highlighted), `selected`, `dimmed`."""
        return self._rows

    @pyqtProperty(str, notify=linesChanged)
    def text(self) -> str:
        """The lines as plain text, as they are copied."""
        return "\n".join(self._lines)

    @pyqtProperty(int, notify=linesChanged)
    def columns(self) -> int:
        """The characters of the longest line: the width of the view's content."""
        return max((len(line) for line in self._lines), default=0)

    @pyqtProperty(int, notify=firstSelectedChanged)
    def firstSelected(self) -> int:
        """The first line of a selected object, -1 for none: the view scrolls to it."""
        return self._first_selected

    @pyqtProperty(str, notify=linesChanged)
    def placeholder(self) -> str:
        """What the view says while the page has no objects."""
        if self._lines:
            return ""
        return "No objects on this page." if self.editor.session is not None else "No device is open."

    @pyqtSlot(bool)
    def setDark(self, dark: bool):
        """The theme QML shows: the colors of the syntax follow it."""
        if dark != self._dark:
            self._dark = dark
            self._html = highlighted(self._lines, dark)
            self._update_marks()

    @pyqtSlot()
    def copy(self):
        """Put the lines on the clipboard."""
        QGuiApplication.clipboard().setText(self.text)

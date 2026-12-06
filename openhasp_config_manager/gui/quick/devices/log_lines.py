"""
`LogLines`: the lines of a log for a `ListView`, oldest first. New entries are appended row by row and the oldest go when
there are more than `MAX_ENTRIES`, so a long log never builds more than the rows that show. Each row has the parts of its
line that are shown in their own style (`LogEntry.segments`) as plain text, and the level of the line.

Lines are selected like the lines of a text: a click selects one, Shift+click and Shift+arrows extend from the anchor
(`select`, `move_selection`). The selection is kept by the serial number of its lines, so it stays on them while new
lines come and the oldest go; it ends with the last of them, a filter or Clear. `selected_text` and `all_text` are the
lines as the widget log view copied them: each line's parts in one, the lines one per line.
"""

from collections.abc import Iterable
from typing import Any, Dict, List, Optional, Tuple

from PyQt6.QtCore import (
    QAbstractListModel,
    QByteArray,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    Qt,
    pyqtProperty,
    pyqtSignal,
    pyqtSlot,
)

from openhasp_config_manager.gui.domain.log_history import MAX_ENTRIES
from openhasp_config_manager.openhasp_client.logs import LogEntry, Segment

NO_PARENT = QModelIndex()
PREFIX, TAG, MESSAGE, LEVEL, SELECTED = (Qt.ItemDataRole.UserRole + offset for offset in range(1, 6))
ROLES = {PREFIX: b"prefix", TAG: b"tag", MESSAGE: b"message", LEVEL: b"level", SELECTED: b"selected"}


def line_values(entry: LogEntry) -> Dict[str, str]:
    """
    A line as a row shows it: `prefix` (the time and the memory, muted), `tag` (bold), `message` (in the color of
    `level`, "" for none).
    """
    parts = {PREFIX: "", TAG: "", MESSAGE: ""}
    for segment, text in entry.segments():
        role = MESSAGE if segment == Segment.MESSAGE else TAG if segment == Segment.TAG else PREFIX
        parts[role] += text
    return {
        "prefix": parts[PREFIX],
        "tag": parts[TAG],
        "message": parts[MESSAGE],
        "level": "" if entry.level is None else str(entry.level),
    }


def line_text(row: Dict[str, str]) -> str:
    """:return: a line as plain text, as the widget log view showed it"""
    return row["prefix"] + row["tag"] + row["message"]


class LogLines(QAbstractListModel):
    """See the module."""

    countChanged = pyqtSignal()
    selectionChanged = pyqtSignal()

    def __init__(self, capacity: int = MAX_ENTRIES, parent: QObject | None = None):
        super().__init__(parent)
        self.capacity = capacity
        self._rows: List[Dict[str, str]] = []
        # the serial number of the first row; the rows have the following ones in order
        self._first = 0
        # the selection: from the line it started at to the one it was extended to (serial numbers), None for none
        self._anchor: Optional[int] = None
        self._current: Optional[int] = None

    @pyqtProperty(int, notify=countChanged)
    def count(self) -> int:
        return len(self._rows)

    def rowCount(self, parent: QModelIndex | QPersistentModelIndex = NO_PARENT) -> int:
        return 0 if parent.isValid() else len(self._rows)

    def roleNames(self) -> dict[int, QByteArray]:
        return {role: QByteArray(name) for role, name in ROLES.items()}

    def data(self, index: QModelIndex | QPersistentModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid() or not 0 <= index.row() < len(self._rows) or role not in ROLES:
            return None
        if role == SELECTED:
            span = self._selected_rows()
            return span is not None and span[0] <= index.row() <= span[1]
        return self._rows[index.row()][ROLES[role].decode()]

    def append(self, entries: Iterable[LogEntry]) -> None:
        """New lines at the end; the oldest go if there are more than `capacity`."""
        rows = [line_values(entry) for entry in entries][-self.capacity :]
        if not rows:
            return
        over = len(self._rows) + len(rows) - self.capacity
        if over > 0:
            self.beginRemoveRows(NO_PARENT, 0, over - 1)
            del self._rows[:over]
            self._first += over
            self.endRemoveRows()
            if self._anchor is not None and self._selected_rows() is None:
                # its lines are gone
                self._set_selection(None, None)
        self.beginInsertRows(NO_PARENT, len(self._rows), len(self._rows) + len(rows) - 1)
        self._rows.extend(rows)
        self.endInsertRows()
        self.countChanged.emit()

    def reset(self, entries: Iterable[LogEntry]) -> None:
        """Every line again (e.g. after the filter changed)."""
        had_selection = self._anchor is not None
        self.beginResetModel()
        self._first += len(self._rows)
        self._rows = [line_values(entry) for entry in entries][-self.capacity :]
        self._anchor = self._current = None
        self.endResetModel()
        self.countChanged.emit()
        if had_selection:
            self.selectionChanged.emit()

    def clear(self) -> None:
        self.reset([])

    def texts(self) -> List[str]:
        """The lines as they are shown (for tests)."""
        return [line_text(row) for row in self._rows]

    # --- the selection ---

    @pyqtProperty(bool, notify=selectionChanged)
    def hasSelection(self) -> bool:
        return self._selected_rows() is not None

    @pyqtProperty(int, notify=selectionChanged)
    def currentRow(self) -> int:
        """The row the selection was extended to last (to keep it in view), -1 without one."""
        if self._current is None or self._selected_rows() is None:
            return -1
        return min(max(self._current - self._first, 0), len(self._rows) - 1)

    @pyqtSlot(int, bool)
    def select(self, row: int, extend: bool = False) -> None:
        """A click on a row: selects it, or (`extend`, Shift) the lines from the anchor to it."""
        if not 0 <= row < len(self._rows):
            return
        serial = self._first + row
        if extend and self.hasSelection:
            self._set_selection(self._anchor, serial)
        else:
            self._set_selection(serial, serial)

    @pyqtSlot(int, bool, int)
    def move_selection(self, delta: int, extend: bool, start: int) -> None:
        """
        An arrow key: the selection moves by `delta` rows (clamped), or (`extend`, Shift) grows or shrinks to there.
        :param start: the row to begin at without a selection (e.g. the last one in view)
        """
        if not self._rows:
            return
        current = self.currentRow
        row = start if current < 0 else current + delta
        self.select(min(max(row, 0), len(self._rows) - 1), extend and current >= 0)

    @pyqtSlot()
    def clear_selection(self) -> None:
        self._set_selection(None, None)

    def selected_text(self) -> str:
        """The selected lines as plain text ("" without a selection)."""
        span = self._selected_rows()
        if span is None:
            return ""
        return "\n".join(line_text(row) for row in self._rows[span[0] : span[1] + 1])

    def all_text(self) -> str:
        return "\n".join(self.texts())

    def _selected_rows(self) -> Optional[Tuple[int, int]]:
        """:return: the first and last selected row that are still there, None for none"""
        if self._anchor is None or self._current is None:
            return None
        low = max(min(self._anchor, self._current) - self._first, 0)
        high = min(max(self._anchor, self._current) - self._first, len(self._rows) - 1)
        return None if high < low else (low, high)

    def _set_selection(self, anchor: Optional[int], current: Optional[int]) -> None:
        before = self._selected_rows()
        if (anchor, current) == (self._anchor, self._current):
            return
        self._anchor, self._current = anchor, current
        after = self._selected_rows()
        spans = [span for span in (before, after) if span is not None]
        if spans:
            # one range over the rows that were or are selected: only their `selected` changes
            low, high = min(span[0] for span in spans), max(span[1] for span in spans)
            self.dataChanged.emit(self.index(low), self.index(high), [SELECTED])
        self.selectionChanged.emit()

    def row(self, index: int) -> Dict[str, str]:
        return dict(self._rows[index])

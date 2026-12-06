"""
`LogLines`: the lines of a log for a `ListView`, oldest first. New entries are appended row by row and the oldest go when
there are more than `MAX_ENTRIES`, so a long log never builds more than the rows that show. Each row has the parts of its
line that are shown in their own style (`LogEntry.segments`) as plain text, and the level of the line.
"""

from collections.abc import Iterable
from typing import Any, Dict, List

from PyQt6.QtCore import (
    QAbstractListModel,
    QByteArray,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    Qt,
    pyqtProperty,
    pyqtSignal,
)

from openhasp_config_manager.gui.domain.log_history import MAX_ENTRIES
from openhasp_config_manager.openhasp_client.logs import LogEntry, Segment

NO_PARENT = QModelIndex()
PREFIX, TAG, MESSAGE, LEVEL = (Qt.ItemDataRole.UserRole + offset for offset in range(1, 5))
ROLES = {PREFIX: b"prefix", TAG: b"tag", MESSAGE: b"message", LEVEL: b"level"}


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


class LogLines(QAbstractListModel):
    """See the module."""

    countChanged = pyqtSignal()

    def __init__(self, capacity: int = MAX_ENTRIES, parent: QObject | None = None):
        super().__init__(parent)
        self.capacity = capacity
        self._rows: List[Dict[str, str]] = []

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
            self.endRemoveRows()
        self.beginInsertRows(NO_PARENT, len(self._rows), len(self._rows) + len(rows) - 1)
        self._rows.extend(rows)
        self.endInsertRows()
        self.countChanged.emit()

    def reset(self, entries: Iterable[LogEntry]) -> None:
        """Every line again (e.g. after the filter changed)."""
        self.beginResetModel()
        self._rows = [line_values(entry) for entry in entries][-self.capacity :]
        self.endResetModel()
        self.countChanged.emit()

    def clear(self) -> None:
        self.reset([])

    def texts(self) -> List[str]:
        """The lines as they are shown (for tests)."""
        return [row["prefix"] + row["tag"] + row["message"] for row in self._rows]

    def row(self, index: int) -> Dict[str, str]:
        return dict(self._rows[index])

"""
What the entries of the menus do (`menus.py`): `Commands` holds the menus as data for QML, and a command per entry `id`
that runs it and says whether it is enabled and checked. QML shows `menus`, binds `shortcuts`, reads `enabledMap` and
`checkedMap` (complete: every entry of the menus has its key, also one no command is registered for yet, which is off,
and so has every registered command, also one of no entry), and calls `trigger(id)`.

A backend registers its entries with `add(id, run, enabled=..., checked=...)` and tells when their state may have
changed with `refresh()` (or `refresh_on(signal)`). A command of no entry (a button in the header of a view) can have
keys of its own (`add(..., keys=["Ctrl+L"])`), which `shortcuts` has too; `remove(id)` takes a command away again.
"""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Optional

from PyQt6.QtCore import QObject, pyqtBoundSignal, pyqtProperty, pyqtSignal, pyqtSlot

from openhasp_config_manager.gui.quick.window.menus import Entry, flat, keys_of, shortcuts

log = logging.getLogger(__name__)


def _always() -> bool:
    return True


@dataclass(frozen=True)
class Command:
    run: Callable[[], None]
    enabled: Callable[[], bool] = _always
    checked: Optional[Callable[[], bool]] = None
    keys: tuple[str, ...] = ()
    """Shortcuts of a command of no entry of the menus."""


class Commands(QObject):
    """See the module."""

    menusChanged = pyqtSignal()
    stateChanged = pyqtSignal()

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._menus: list[Entry] = []
        self._shortcuts: list[dict[str, str]] = []
        self._commands: dict[str, Command] = {}
        self._enabled: dict[str, bool] = {}
        self._checked: dict[str, bool] = {}

    # -- for the backends -----------------------------------------------------------------------------------------

    def set_menus(self, menus: Sequence[Entry]) -> None:
        self._menus = list(menus)
        self._update_shortcuts()
        self.refresh()

    def _update_shortcuts(self) -> None:
        in_menus = {item["id"] for item in flat(self._menus)}
        extra = [
            {"id": id, "sequence": key} for id, command in self._commands.items() if id not in in_menus for key in command.keys
        ]
        self._shortcuts = shortcuts(self._menus) + extra
        self.menusChanged.emit()

    def add(
        self,
        id: str,
        run: Callable[[], None],
        enabled: Callable[[], bool] = _always,
        checked: Optional[Callable[[], bool]] = None,
        keys: Sequence[str] = (),
    ) -> None:
        """
        The command of the entry `id`: `run` does it, `enabled` and `checked` (for a checkable entry) say its state.
        :param keys: shortcuts of a command that has no entry in the menus (an entry has its keys in the menus)
        """
        if id in self._commands:
            raise ValueError(f"the command {id!r} is registered already")
        self._commands[id] = Command(run, enabled, checked, tuple(keys_of(*keys)))
        if keys:
            self._update_shortcuts()
        self.refresh()

    def remove(self, id: str) -> None:
        """Takes the command `id` away (its entry in the menus stays, off)."""
        command = self._commands.pop(id)
        if command.keys:
            self._update_shortcuts()
        self.refresh()

    def has(self, id: str) -> bool:
        return id in self._commands

    def refresh(self) -> None:
        """Asks every command for its state again; QML hears of it only if it changed."""
        # also a command of no entry (a button of a toolbar may bind to it)
        ids = list(dict.fromkeys([*(item["id"] for item in flat(self._menus)), *self._commands]))
        enabled = {id: id in self._commands and self._commands[id].enabled() for id in ids}
        checked = {id: self._is_checked(id) for id in ids}
        if enabled != self._enabled or checked != self._checked:
            self._enabled, self._checked = enabled, checked
            self.stateChanged.emit()

    def refresh_on(self, signal: pyqtBoundSignal) -> None:
        """Asks again whenever `signal` is emitted."""
        signal.connect(self._refresh_after)

    def _refresh_after(self, *_: Any) -> None:
        self.refresh()

    def _is_checked(self, id: str) -> bool:
        command = self._commands.get(id)
        return command is not None and command.checked is not None and command.checked()

    # -- for QML --------------------------------------------------------------------------------------------------

    @pyqtProperty("QVariantList", notify=menusChanged)
    def menus(self) -> list[Entry]:
        """The menus of the bar (see `menus.py`)."""
        return self._menus

    @pyqtProperty("QVariantList", notify=menusChanged)
    def shortcuts(self) -> list[dict[str, str]]:
        """Every shortcut of the menus as `{id, sequence}`."""
        return self._shortcuts

    @pyqtProperty("QVariantMap", notify=stateChanged)
    def enabledMap(self) -> dict[str, bool]:
        return self._enabled

    @pyqtProperty("QVariantMap", notify=stateChanged)
    def checkedMap(self) -> dict[str, bool]:
        return self._checked

    @pyqtSlot(str)
    def trigger(self, id: str) -> None:
        """Does what the entry `id` does; nothing while it is off (a key pressed as it turned off)."""
        command = self._commands[id]
        if not command.enabled():
            log.debug("Not running %s: it is off", id)
            return
        command.run()
        self.refresh()

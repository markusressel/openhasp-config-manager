"""
The questions and notes of the window, inside it (`DialogHost.qml`): a card over a dimmed window, never a window of its
own. Ported from xtouch-daemon (`window/dialogs.py`), with a text field (`ask_text`), a choice list (`choose`), a check
box (`ask_checked`) and a detail text. Only choosing a folder (`choose_directory`) is the desktop's own dialog: a file
browser can't be an item of the window.

`Dialogs.ask()` returns the id of the button pressed. While it waits the event loop keeps running (as `QMessageBox.exec`
does), so the code that asks stays one function. Everything else keeps running meanwhile too (a tab can be closed, a
device loaded again): code that asks checks afterwards that what it works on is still there. Tests give the window a
fake with the same methods (`tests/gui/quick/support/dialogs.py`): it answers at once and records what it was asked.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Optional, Protocol

from PyQt6.QtCore import QEventLoop, QObject, pyqtProperty, pyqtSignal, pyqtSlot

SAVE, DISCARD, CANCEL, YES, NO, OK = "save", "discard", "cancel", "yes", "no", "ok"


@dataclass(frozen=True)
class Button:
    id: str
    text: str
    role: str = "plain"
    """`accept` (the one to press: highlighted), `destroy` (drops something), `reject` (what Esc does), or `plain`."""


SAVE_DISCARD_CANCEL = (
    Button(SAVE, "Save", "accept"),
    Button(DISCARD, "Discard", "destroy"),
    Button(CANCEL, "Cancel", "reject"),
)
YES_CANCEL = (Button(YES, "Yes", "accept"), Button(CANCEL, "Cancel", "reject"))
DISCARD_CANCEL = (Button(DISCARD, "Discard", "destroy"), Button(CANCEL, "Cancel", "reject"))
OK_CANCEL = (Button(OK, "Ok", "accept"), Button(CANCEL, "Cancel", "reject"))


class Asker(Protocol):
    """What the window needs of its dialogs (the real ones and the fakes of the tests)."""

    def ask(self, title: str, text: str, buttons: Sequence[Button], detail: str = "", rich: bool = False) -> str: ...

    def ask_checked(
        self, title: str, text: str, buttons: Sequence[Button], check: str, checked: bool = False, detail: str = ""
    ) -> tuple[str, bool]: ...

    def ask_text(self, title: str, label: str, default: str = "", selected: Optional[int] = None) -> Optional[str]: ...

    def choose(self, title: str, label: str, options: Sequence[str], current: int = 0) -> Optional[str]: ...

    def tell(self, title: str, text: str, detail: str = "") -> None: ...

    def choose_directory(self, title: str, start: str = "") -> Optional[str]: ...


def _empty() -> dict[str, Any]:
    """What the dialog shows: every key QML reads, also while none is open."""
    return {
        "open": False,
        # "question" (buttons), "text" (a text field), "choice" (a list to choose from)
        "kind": "question",
        "title": "",
        "text": "",
        "detail": "",
        "rich": False,
        "buttons": [],
        # the label of the check box, "" for none
        "check": "",
        "checked": False,
        # of "text": the label of the field and its text; of "choice": the options and the index chosen
        "label": "",
        "value": "",
        # of "text": how much of the text is selected when it shows (from its start), -1 for nothing
        "selected": -1,
        "options": [],
        "current": 0,
    }


class Dialogs(QObject):
    """The dialog of the window: one at a time (see the module). QML shows `dialog` and calls the slots."""

    changed = pyqtSignal(arguments=[])

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._dialog = _empty()
        self._cancel = CANCEL
        self._waiting: Optional[tuple[QEventLoop, list[tuple[str, dict[str, Any]]]]] = None
        """The loop of the question that waits, and where its answer goes (a question has its own)."""
        self._depth = 0

    @pyqtProperty("QVariantMap", notify=changed)
    def dialog(self) -> dict[str, Any]:
        """What the dialog shows (see `_empty`)."""
        return dict(self._dialog)

    @pyqtProperty(bool, notify=changed)
    def isOpen(self) -> bool:
        return self._dialog["open"]

    @property
    def waiting(self) -> int:
        """How many questions wait for their answer, nested in each other (quitting must answer them first)."""
        return self._depth

    def ask(self, title: str, text: str, buttons: Sequence[Button], detail: str = "", rich: bool = False) -> str:
        """Shows a question and returns the id of the button pressed (Esc: the one that rejects)."""
        return self._show(title=title, text=text, buttons=buttons, detail=detail, rich=rich)[0]

    def ask_checked(
        self, title: str, text: str, buttons: Sequence[Button], check: str, checked: bool = False, detail: str = ""
    ) -> tuple[str, bool]:
        """A question with a check box: the id of the button pressed and whether the box was checked."""
        answer, shown = self._show(title=title, text=text, buttons=buttons, detail=detail, check=check, checked=checked)
        return answer, shown["checked"]

    def ask_text(self, title: str, label: str, default: str = "", selected: Optional[int] = None) -> Optional[str]:
        """
        Asks for a text: the text, None if cancelled. The field shows `default` with its first `selected` characters
        selected (e.g. the name of a file without its extension); None: nothing, the cursor at its end.
        """
        answer, shown = self._show(
            title=title, buttons=OK_CANCEL, kind="text", label=label, value=default, selected=-1 if selected is None else selected
        )
        return shown["value"] if answer == OK else None

    def choose(self, title: str, label: str, options: Sequence[str], current: int = 0) -> Optional[str]:
        """Asks to choose one of the options: the one chosen, None if cancelled."""
        answer, shown = self._show(
            title=title, buttons=OK_CANCEL, kind="choice", label=label, options=list(options), current=current
        )
        chosen = shown["current"]
        return options[chosen] if answer == OK and 0 <= chosen < len(options) else None

    def tell(self, title: str, text: str, detail: str = "") -> None:
        """Shows a note with Ok."""
        self._show(title=title, text=text, detail=detail, buttons=(Button(OK, "Ok", "accept"),))

    def choose_directory(self, title: str, start: str = "") -> Optional[str]:
        """The folder dialog of the desktop (a window of its own, see the module): the folder chosen, None if cancelled."""
        from PyQt6.QtWidgets import QFileDialog

        chosen = QFileDialog.getExistingDirectory(None, title, start)
        return chosen or None

    def _show(self, buttons: Sequence[Button], **shown: Any) -> tuple[str, dict[str, Any]]:
        """:return: the id of the button pressed, and the dialog as it was answered (its check box, field, choice)"""
        if self._dialog["open"]:
            # a question while one waits: the old one is answered with its rejecting button first
            self.answer(self._cancel)
        self._dialog = {
            **_empty(),
            **shown,
            "open": True,
            "buttons": [{"id": b.id, "text": b.text, "role": b.role} for b in buttons],
        }
        reject = next((b.id for b in buttons if b.role == "reject"), None)
        cancel = self._cancel = reject if reject is not None else buttons[-1].id
        self.changed.emit()
        loop, answer = QEventLoop(), []  # type: tuple[QEventLoop, list[tuple[str, dict[str, Any]]]]
        waiting = self._waiting = loop, answer
        self._depth += 1
        try:
            loop.exec()
        finally:
            self._depth -= 1
        if not answer:
            # the loop ended without an answer: the application quits (`QCoreApplication.exit` ends every loop, and
            # a loop started after it returns at once). The question is answered with its Esc.
            assert self._waiting is waiting, "a question that replaced this one answered it"
            self.answer(cancel)
        return answer[0]

    @pyqtSlot(str)
    def answer(self, button: str) -> None:
        """QML: a button was pressed."""
        if not self._dialog["open"]:
            return
        self._dialog = {**self._dialog, "open": False}
        self.changed.emit()
        if self._waiting is not None:
            loop, answer = self._waiting
            answer.append((button, self._dialog))
            self._waiting = None
            loop.quit()

    @pyqtSlot()
    def reject(self) -> None:
        """QML: Esc."""
        self.answer(self._cancel)

    @pyqtSlot(bool)
    def setChecked(self, checked: bool) -> None:
        """QML: the check box."""
        self._set("checked", checked)

    @pyqtSlot(str)
    def setValue(self, value: str) -> None:
        """QML: the text field."""
        self._set("value", value)

    @pyqtSlot(int)
    def setCurrent(self, index: int) -> None:
        """QML: the choice."""
        self._set("current", index)

    def _set(self, key: str, value: Any) -> None:
        if self._dialog["open"] and self._dialog[key] != value:
            self._dialog = {**self._dialog, key: value}
            self.changed.emit()

"""The dialogs of the window in Qt Quick for the tests: they answer at once and record what they were asked."""

from collections.abc import Sequence
from typing import Optional

from openhasp_config_manager.gui.quick.window.dialogs import CANCEL, Button


class FakeDialogs:
    """
    Answers the questions of the window (see `gui/quick/window/dialogs.py`) and records them. A question is answered with
    the first of `answers` (scripted, used up in order), else with `answer`; a question without such a button gets its Esc.
    """

    def __init__(self, answer: str = CANCEL) -> None:
        self.answer = answer
        self.answers: list[str] = []
        """The ids of the buttons of the next questions, in order, before `answer`."""
        self.checked: Optional[bool] = None
        """What `ask_checked` returns for its check box, None for what it was given."""
        self.texts: list[Optional[str]] = []
        """The answers of the next `ask_text`s (None: cancelled); without one it is cancelled."""
        self.choices: list[Optional[str]] = []
        """The answers of the next `choose`s (None: cancelled); without one it is cancelled."""
        self.directories: list[Optional[str]] = []
        """The answers of the next `choose_directory`s (None: cancelled); without one it is cancelled."""
        self.asked: list[tuple[str, str]] = []
        """(title, text) of every question and note, in order."""
        self.on_ask = None
        """Called with the title of each question before it is answered (e.g. to close a tab meanwhile)."""

    @property
    def titles(self) -> list[str]:
        return [title for title, _ in self.asked]

    def _record(self, title: str, text: str) -> None:
        self.asked.append((title, text))
        if self.on_ask is not None:
            self.on_ask(title)

    def ask(self, title: str, text: str, buttons: Sequence[Button], detail: str = "", rich: bool = False) -> str:
        self._record(title, text)
        ids = [button.id for button in buttons]
        wanted = self.answers.pop(0) if self.answers else self.answer
        if wanted in ids:
            return wanted
        return next(button.id for button in buttons if button.role == "reject")

    def ask_checked(
        self, title: str, text: str, buttons: Sequence[Button], check: str, checked: bool = False, detail: str = ""
    ) -> tuple[str, bool]:
        answer = self.ask(title, text, buttons, detail)
        return answer, checked if self.checked is None else self.checked

    def ask_text(self, title: str, label: str, default: str = "", selected: Optional[int] = None) -> Optional[str]:
        self._record(title, label)
        return self.texts.pop(0) if self.texts else None

    def choose(self, title: str, label: str, options: Sequence[str], current: int = 0) -> Optional[str]:
        self._record(title, label)
        return self.choices.pop(0) if self.choices else None

    def tell(self, title: str, text: str, detail: str = "") -> None:
        self._record(title, text)

    def choose_directory(self, title: str, start: str = "") -> Optional[str]:
        self._record(title, start)
        return self.directories.pop(0) if self.directories else None

"""
Folding as a projection of a file (Spike 2 of the move to Qt Quick, `docs/development/qt-quick-migration.md`): the editor shows a *view text* in which every folded range of the file is replaced
by a placeholder, and converts positions, lines and edits between the view and the file. The file's text is the truth; the
view is computed from it. Undo and redo work on the file's text, because folding changes the view's text and the undo of the
text widget can't tell a fold from an edit. Qt-free.

Coordinates: positions are character offsets, lines start at 0. A fold covers the file range `[start, end)`; in the view it is
its placeholder, `[view start, view start + len(placeholder))`. A position strictly inside a placeholder has no position in the
file; `bias` says which edge of the fold it goes to. Edits and folds report what to change in the view as `Change`s, so the
widget can replace only that range instead of setting the whole text.
"""

from dataclasses import dataclass, replace
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

PLACEHOLDER = " … "


@dataclass(frozen=True)
class Fold:
    """A folded range `[start, end)` of the file. Its text doesn't change while it is folded: an edit that touches it unfolds it."""

    start: int
    end: int
    # the line of `start`, and how many line breaks the fold hides (they are kept up to date, so lines map without counting)
    line: int
    hidden_lines: int
    placeholder: str = PLACEHOLDER

    @property
    def hidden(self) -> int:
        """How much shorter the view is than the file because of this fold."""
        return self.end - self.start - len(self.placeholder)


@dataclass(frozen=True)
class Change:
    """Replace `removed` characters at `position` with `text`: an edit of the view text (or of the file text)."""

    position: int
    removed: int
    text: str


@dataclass
class _Step:
    """An edit of the file, for undo: `removed` was replaced by `added` at `position`."""

    position: int
    removed: str
    added: str

    def absorb(self, other: "_Step") -> bool:
        """Merge an edit made right after this one into it, if both are typing in a row. :return: whether it merged"""
        if other.removed == "" and other.position == self.position + len(self.added) and "\n" not in other.added:
            if self.added == "" and self.removed != "":
                return False
            self.added += other.added
            return True
        if self.added == "" and other.added == "" and self.removed and "\n" not in other.removed:
            if other.position + len(other.removed) == self.position:  # backspace
                self.position, self.removed = other.position, other.removed + self.removed
                return True
            if other.position == self.position:  # delete
                self.removed += other.removed
                return True
        return False


class FoldedText:
    def __init__(self, text: str = ""):
        self._text = text
        self._folds: List[Fold] = []
        self._undo: List[_Step] = []
        self._redo: List[_Step] = []
        self._merge = False

    # --- the texts ---

    @property
    def text(self) -> str:
        """The file's text."""
        return self._text

    @property
    def folds(self) -> Tuple[Fold, ...]:
        """The folds, in the order of the text. They never overlap."""
        return tuple(self._folds)

    def set_text(self, text: str):
        """A new text (loaded from disk): no folds, no history."""
        self._text = text
        self._folds = []
        self._undo, self._redo = [], []
        self._merge = False

    @property
    def view_length(self) -> int:
        return len(self._text) - sum(fold.hidden for fold in self._folds)

    def view_text(self) -> str:
        return self.view_slice(0, self.view_length)

    def view_slice(self, start: int, end: int) -> str:
        """The view's text from `start` to `end`, without building the whole view."""
        out = []
        view = file = 0
        for fold in self._folds:
            if view >= end:
                break
            plain = fold.start - file
            _clip(out, self._text[file : fold.start], view, start, end)
            view += plain
            _clip(out, fold.placeholder, view, start, end)
            view += len(fold.placeholder)
            file = fold.end
        _clip(out, self._text[file:], view, start, end)
        return "".join(out)

    # --- positions and lines ---

    def to_view(self, position: int, bias: int = -1) -> int:
        """The view position of a file position. One inside a fold goes to the start (`bias` < 0) or end of its placeholder."""
        hidden = 0
        for fold in self._folds:
            if position <= fold.start:
                break
            if position >= fold.end:
                hidden += fold.hidden
                continue
            start = fold.start - hidden
            return start if bias < 0 else start + len(fold.placeholder)
        return position - hidden

    def to_file(self, position: int, bias: int = -1) -> int:
        """The file position of a view position. One inside a placeholder goes to the start (`bias` < 0) or end of its fold."""
        hidden = 0
        for fold in self._folds:
            start = fold.start - hidden
            if position <= start:
                break
            if position >= start + len(fold.placeholder):
                hidden += fold.hidden
                continue
            return fold.start if bias < 0 else fold.end
        return position + hidden

    def to_view_range(self, start: int, end: int) -> Tuple[int, int]:
        """A file range (a selection, an issue, a search hit) in the view: it grows to whole placeholders."""
        return self.to_view(start, -1), self.to_view(end, +1)

    def to_file_range(self, start: int, end: int) -> Tuple[int, int]:
        """A view range (a selection) in the file: a placeholder in it, even partly, stands for its whole fold."""
        return self.to_file(start, -1), self.to_file(end, +1)

    def placeholder_at(self, position: int) -> Optional[Tuple[Fold, int]]:
        """:return: the fold whose placeholder a view position is strictly inside, with the view start of the placeholder"""
        hidden = 0
        for fold in self._folds:
            start = fold.start - hidden
            if position <= start:
                return None
            if position < start + len(fold.placeholder):
                return fold, start
            hidden += fold.hidden
        return None

    def placeholder_of_char(self, position: int) -> Optional[Fold]:
        """:return: the fold whose placeholder has the character at a view position (from `position` to `position + 1`)"""
        hidden = 0
        for fold in self._folds:
            start = fold.start - hidden
            if position < start:
                return None
            if position < start + len(fold.placeholder):
                return fold
            hidden += fold.hidden
        return None

    def fold_at_line(self, line: int) -> Optional[Fold]:
        """:return: the fold that starts on a file line (from 0), None if none does"""
        return next((fold for fold in self._folds if fold.line == line), None)

    def folds_over(self, start: int, end: int) -> List[Fold]:
        """:return: the folds that hide a part of a file range (an empty range: the folds it is inside of)"""
        return [fold for fold in self._folds if (fold.start < end and start < fold.end) or fold.start < start < fold.end]

    def view_start(self, fold: Fold) -> int:
        return fold.start - sum(other.hidden for other in self._folds if other.start < fold.start)

    def file_line(self, view_line: int) -> int:
        """The file line of a view line (the line of a placeholder is the first line of its fold)."""
        hidden = 0
        for fold in self._folds:
            if view_line <= fold.line - hidden:
                break
            hidden += fold.hidden_lines
        return view_line + hidden

    def view_line(self, file_line: int) -> int:
        """The view line of a file line: lines inside a fold are on the line of its placeholder."""
        hidden = 0
        for fold in self._folds:
            if file_line <= fold.line:
                break
            if file_line <= fold.line + fold.hidden_lines:
                return fold.line - hidden
            hidden += fold.hidden_lines
        return file_line - hidden

    # --- folding ---

    def fold(self, start: int, end: int, placeholder: str = PLACEHOLDER) -> Optional[Change]:
        """
        Fold a range of the file. Folds inside it are absorbed (unfolding it shows their text); a range that overlaps a fold
        partly can't be folded. :return: the change of the view, None if the range is folded already
        """
        changes = self.fold_all([(start, end)], placeholder)
        return changes[0] if changes else None

    def fold_all(self, ranges: Iterable[Tuple[int, int]], placeholder: str = PLACEHOLDER) -> List[Change]:
        """
        Fold several ranges at once. :return: the changes of the view, last first, each in the coordinates of the view
        before any of them: applied in this order, none moves the ones after it.
        """
        changes = []
        new = []
        for start, end in sorted(ranges):
            if not 0 <= start < end <= len(self._text):
                raise ValueError(f"not a range of the text: {start}..{end}")
            inside = [fold for fold in self._folds if start <= fold.start and fold.end <= end]
            if any(fold.start == start and fold.end == end for fold in inside):
                continue
            if any(fold.start < end and fold.end > start and fold not in inside for fold in self._folds):
                raise ValueError(f"{start}..{end} overlaps a fold")
            if new and start < new[-1].end:
                raise ValueError(f"{start}..{end} overlaps another range")
            view_start, view_end = self.to_view(start), self.to_view(end)
            changes.append(Change(view_start, view_end - view_start, placeholder))
            line = self._text.count("\n", 0, start)
            new.append(Fold(start, end, line, self._text.count("\n", start, end) - placeholder.count("\n"), placeholder))
            self._folds = [fold for fold in self._folds if fold not in inside]
        self._folds = sorted(self._folds + new, key=lambda fold: fold.start)
        return changes[::-1]

    def unfold(self, fold: Fold) -> Change:
        """:return: the change of the view"""
        change = Change(self.view_start(fold), len(fold.placeholder), self._text[fold.start : fold.end])
        self._folds.remove(fold)
        return change

    def unfold_stale(self, ranges: Iterable[Tuple[int, int]]) -> List[Change]:
        """
        Unfold the folds that are none of `ranges` anymore (the ranges of the objects that can be folded now): an edit
        outside of a fold can still change what it folds, e.g. deleting the `{` of its object.
        :return: the changes of the view, last first (see `fold_all`)
        """
        valid = set(ranges)
        stale = [fold for fold in self._folds if (fold.start, fold.end) not in valid]
        return [self.unfold(fold) for fold in reversed(stale)]

    def unfold_all(self) -> List[Change]:
        """:return: the changes of the view, last first (see `fold_all`)"""
        changes = []
        hidden = 0
        for fold in self._folds:
            changes.append(Change(fold.start - hidden, len(fold.placeholder), self._text[fold.start : fold.end]))
            hidden += fold.hidden
        self._folds = []
        return changes[::-1]

    # --- edits ---

    def edit_view(self, position: int, removed: int, added: str) -> Optional[Change]:
        """
        An edit the user made in the view (the widget changed its text already): it becomes an edit of the file. An edit that
        removes whole placeholders removes their folded text. One that would change only a part of a placeholder (typing into
        it, a backspace after it) is refused: the fold opens instead and the file stays as it was.
        :return: None if the view is right, else the change that makes the edited view right again
        """
        end = position + removed
        partial = []
        hidden = 0
        for fold in self._folds:
            start = fold.start - hidden
            if start >= end:
                break
            hidden += fold.hidden
            stop = start + len(fold.placeholder)
            if _cuts(start, stop, position, end):
                partial.append((fold, start, stop))
        if not partial:
            self.edit_file(self.to_file(position, -1), self.to_file(end, +1) - self.to_file(position, -1), added)
            return None
        span_start = min([position] + [start for _, start, _ in partial])
        span_end = max([end] + [stop for _, _, stop in partial])
        file_start, file_end = self.to_file(span_start, -1), self.to_file(span_end, +1)
        for fold, _, _ in partial:
            self._folds.remove(fold)
        text = self.view_slice(self.to_view(file_start, -1), self.to_view(file_end, +1))
        self._merge = False
        return Change(span_start, span_end - span_start + len(added) - removed, text)

    def edit_file(self, position: int, removed: int, added: str, record: bool = True, amend: bool = False) -> Change:
        """
        Change the file's text (an edit of the view mapped to the file, an undo, a change from outside). Folds after it move,
        folds it touches open.
        :param amend: change what the last step of the history added (it must be the replaced range), instead of a step of
            its own (the changes of a color picker while it is open); a step that ends up changing nothing goes
        :return: the change of the view, in the coordinates of the view before the edit
        """
        end = position + removed
        touched = [
            fold for fold in self._folds if fold.start < end and fold.end > position or fold.start < position < fold.end
        ]
        span_start = min([position] + [fold.start for fold in touched])
        span_end = max([end] + [fold.end for fold in touched])
        view_start, view_end = self.to_view(span_start, -1), self.to_view(span_end, +1)
        old = self._text[position:end]
        self._text = self._text[:position] + added + self._text[end:]
        delta, lines = len(added) - removed, added.count("\n") - old.count("\n")
        self._folds = [
            replace(fold, start=fold.start + delta, end=fold.end + delta, line=fold.line + lines)
            if fold.start >= end
            else fold
            for fold in self._folds
            if fold not in touched
        ]
        last = self._undo[-1] if self._undo else None
        if record and amend and last is not None and last.position == position and len(last.added) == removed:
            last.added = added
            self._redo = []
            self._merge = False
            if last.added == last.removed:
                self._undo.pop()
        elif record:
            self._record(_Step(position, old, added))
        return Change(view_start, view_end - view_start, self._text[span_start : span_end + delta])

    # --- undo ---

    def break_merge(self):
        """The next edit starts a step of its own (the cursor moved, the editor lost the focus, ...)."""
        self._merge = False

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    def undo(self) -> Optional[Tuple[Change, int]]:
        """:return: the change of the view and the view position of the cursor after it, None if there is nothing to undo"""
        if not self._undo:
            return None
        step = self._undo.pop()
        self._redo.append(step)
        self._merge = False
        change = self.edit_file(step.position, len(step.added), step.removed, record=False)
        return change, self.to_view(step.position + len(step.removed), +1)

    def redo(self) -> Optional[Tuple[Change, int]]:
        if not self._redo:
            return None
        step = self._redo.pop()
        self._undo.append(step)
        self._merge = False
        change = self.edit_file(step.position, len(step.removed), step.added, record=False)
        return change, self.to_view(step.position + len(step.added), +1)

    def _record(self, step: _Step):
        self._redo = []
        if self._merge and self._undo and self._undo[-1].absorb(step):
            return
        self._undo.append(step)
        self._merge = True


def line_starts(text: str) -> List[int]:
    """:return: the position of the start of every line of a text"""
    starts, position = [0], -1
    while (position := text.find("\n", position + 1)) >= 0:
        starts.append(position + 1)
    return starts


def fold_range(text: str, starts: Sequence[int], first: int, last: int) -> Optional[Tuple[int, int]]:
    """
    The file range a fold of the lines `first`..`last` (from 1, as `TextStructure.foldable` gives them) covers: from the
    end of the first line to the first character of the last one, so the view shows `{ … }`. None if they are not
    lines of the text.
    """
    if not 1 <= first < last <= len(starts):
        return None
    start = starts[first] - 1
    end_of_last = starts[last] - 1 if last < len(starts) else len(text)
    line = text[starts[last - 1] : end_of_last]
    end = starts[last - 1] + len(line) - len(line.lstrip())
    return (start, end) if start < end else None


def fold_ranges(text: str, foldable: Iterable[Tuple[int, int]]) -> Dict[int, Tuple[int, int]]:
    """:return: the first line (from 1) of every foldable object -> its fold range in the text (see `fold_range`)"""
    starts = line_starts(text)
    result = {}
    for first, last in foldable:
        found = fold_range(text, starts, first, last)
        if found is not None:
            result[first] = found
    return result


def apply(text: str, changes: Sequence[Change]) -> str:
    """Apply changes to a text in order (what the widget does with them; for tests)."""
    for change in changes:
        text = text[: change.position] + change.text + text[change.position + change.removed :]
    return text


def _cuts(start: int, stop: int, position: int, end: int) -> bool:
    """Whether an edit of `[position, end)` changes a part of `[start, stop)`, but not all of it."""
    if position == end:
        return start < position < stop
    return start < end and stop > position and not (position <= start and stop <= end)


def _clip(out: List[str], piece: str, at: int, start: int, end: int):
    """Add the part of `piece` (at view position `at`) that is inside `[start, end)`."""
    low, high = max(start - at, 0), min(end - at, len(piece))
    if low < high:
        out.append(piece[low:high])

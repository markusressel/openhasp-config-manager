"""
The menus of the window and their keys, as data (from xtouch-daemon's `window/menus.py`). QML draws the menu bar from it
(`AppMenuBar.qml`, `AppMenu.qml`) and binds the shortcuts of the application (`Main.qml`); what an entry does, and whether
it is enabled or checked, is up to `Commands` (`commands.py`), by the `id` of the entry.

An entry is a dict: `id`, `text` (with `&` before the letter of its mnemonic), `label` (the text without it),
`mnemonic`, `keys` (the shortcuts, portable, e.g. `Ctrl+S`), `shortcut` (the first one as the desktop writes it),
`description` (a line under the entry), `checkable`. A separator is `SEPARATOR` (`id` "-"); a submenu has `id` "+" and
`entries`; a menu of the bar has an `id` of its own and `entries`. Every key is always there, so QML needs no guards.

To add a menu or an entry: add it to `window_menus` (or a function it calls) and register its `id` with `Commands`.
"""

from collections.abc import Sequence
from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence

type Entry = dict[str, Any]

SEPARATOR: Entry = {"id": "-", "text": "", "label": "", "mnemonic": "", "keys": [], "shortcut": "", "description": ""}
Std = QKeySequence.StandardKey

TOOL_PREFIX = "tool."
"""The entry that opens and closes a tool window: `tool.<name of the view>`."""
SHOW_RAILS = "rails"
RESET_LAYOUT = "layout.reset"


def keys_of(*keys: Std | str) -> list[str]:
    """The shortcuts of a standard key on this platform and of plain sequences, as `Shortcut` takes them."""
    found: list[str] = []
    for key in keys:
        if isinstance(key, str):
            found.append(QKeySequence(key).toString())
            continue
        # not the keys of the media keyboards some platforms list (a Save key)
        found += [sequence.toString() for sequence in QKeySequence.keyBindings(key) if _is_typed(sequence)]
    return list(dict.fromkeys(found))


def _is_typed(sequence: QKeySequence) -> bool:
    """Whether `sequence` is typed on a plain keyboard: with Ctrl or Alt, or a function key or Delete."""
    if sequence.isEmpty():
        return False
    first = sequence[0]
    typed = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.MetaModifier
    return (
        bool(first.keyboardModifiers() & typed)
        or first.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace)
        or (Qt.Key.Key_F1 <= first.key() <= Qt.Key.Key_F35)
    )


def native(sequence: str) -> str:
    """A shortcut as the desktop writes it (`Ctrl+S`)."""
    return QKeySequence(sequence).toString(QKeySequence.SequenceFormat.NativeText)


def entry(id: str, text: str, *keys: Std | str, description: str = "", checkable: bool = False) -> Entry:
    """An entry of a menu; `keys` are its shortcuts, standard keys or sequences like `Ctrl+D`."""
    found = keys_of(*keys)
    return {
        "id": id,
        "text": text,
        "label": plain(text),
        "mnemonic": mnemonic(text),
        "keys": found,
        "shortcut": native(found[0]) if found else "",
        "description": description,
        "checkable": checkable,
    }


def submenu(text: str, entries: list[Entry]) -> Entry:
    return {
        "id": "+",
        "text": text,
        "label": plain(text),
        "mnemonic": mnemonic(text),
        "keys": [],
        "shortcut": "",
        "description": "",
        "entries": entries,
    }


def menu(id: str, text: str, entries: list[Entry]) -> Entry:
    """A menu of the bar, whose title has the mnemonic of Alt+<letter>."""
    return {"id": id, "text": text, "label": plain(text), "mnemonic": mnemonic(text), "entries": entries}


def plain(text: str) -> str:
    """`text` without its mnemonic marker (`&Save` is `Save`)."""
    return text.replace("&", "")


def mnemonic(text: str) -> str:
    """The letter after the `&` of `text`, lower case; "" for none."""
    at = text.find("&")
    return text[at + 1].lower() if 0 <= at < len(text) - 1 else ""


def flat(entries: Sequence[Entry]) -> list[Entry]:
    """Every entry of the menus, those of the submenus too, without separators and submenus themselves."""
    found: list[Entry] = []
    for item in entries:
        if "entries" in item:
            found += flat(item["entries"])
        elif item["id"] not in ("-", "+"):
            found.append(item)
    return found


def shortcuts(menus: Sequence[Entry]) -> list[dict[str, str]]:
    """Every shortcut of the menus as `{id, sequence}`, for an `Instantiator` of `Shortcut`s."""
    return [{"id": item["id"], "sequence": key} for item in flat(menus) for key in item["keys"]]


def tool_window_entries(views: Sequence[tuple[str, str]]) -> list[Entry]:
    """
    The entries of the View menu for the tool windows: one per view (`views`: its name and title) to open and close it,
    Alt+1 for the first (like IntelliJ), the rails, and putting everything back where it was at the first start.
    """
    return [
        *(
            entry(f"{TOOL_PREFIX}{name}", title, f"Alt+{number}", checkable=True)
            for number, (name, title) in enumerate(views, start=1)
        ),
        entry(
            SHOW_RAILS,
            "Tool window &bars",
            description="A button for each panel at the edges of the window",
            checkable=True,
        ),
        SEPARATOR,
        entry(
            RESET_LAYOUT,
            "&Restore default layout",
            description="Show all panels again and put them back where they were at the first start",
        ),
    ]


def window_menus(views: Sequence[tuple[str, str]]) -> list[Entry]:
    """
    The menus of the window; `views` are the tool windows (name, title) in the order of the View menu. Only the View
    menu so far: File, Edit, Page, Plate and Help come with the shell (`docs/qt-quick-phase-1b.md`, §3).
    """
    return [menu("view", "&View", tool_window_entries(views))]

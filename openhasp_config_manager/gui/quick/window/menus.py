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

import re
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
    """`text` without its mnemonic marker (`&Save` is `Save`); `&&` is a `&` of the text."""
    return re.sub(r"&(&?)", r"\1", text)


def escape(text: str) -> str:
    """`text` as the text of an entry, its `&`s kept (a path of a recent directory)."""
    return text.replace("&", "&&")


def mnemonic(text: str) -> str:
    """The letter after the `&` of `text`, lower case; "" for none (`&&` is a `&` of the text, no marker)."""
    found = re.search(r"(?<!&)(?:&&)*&([^&])", text)
    return found.group(1).lower() if found else ""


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


# the ids of the entries (`Commands` runs them: `shell.py`, `draft_actions.py`, the tool windows)
SAVE, REVERT, DEPLOY, DEPLOY_PURGE, RELOAD, QUIT = "save", "revert", "deploy", "deploy_purge", "reload", "quit"
UNDO, REDO, EDIT_MODE, SNAP, RESET_INTERACTIONS = "undo", "redo", "edit_mode", "snap", "reset_interactions"
CUT, COPY, PASTE, DUPLICATE, REMOVE = "cut", "copy", "paste", "duplicate", "remove"
PAGE_PREVIOUS, PAGE_NEXT = "page.previous", "page.next"
PLATE_LIVE, PLATE_RESTORE, PLATE_CLEAR = "plate.live", "plate.restore", "plate.clear"
ZOOM_IN, ZOOM_OUT, ZOOM_FIT = "zoom.in", "zoom.out", "zoom.fit"
UI_ZOOM_IN, UI_ZOOM_OUT, UI_ZOOM_RESET = "ui_zoom.in", "ui_zoom.out", "ui_zoom.reset"
THEME_DARK, THEME_LIGHT = "theme.dark", "theme.light"
KEYS = "keys"
ABOUT = "about"
OPEN_DIR = "open_dir"
RECENT_PREFIX = "recent."
"""The entry that opens a recently opened config directory: `recent.<index in the list>`."""

EDIT_IDS = {UNDO: "undo", REDO: "redo", CUT: "cut", COPY: "copy", PASTE: "paste", DUPLICATE: "duplicate", REMOVE: "remove"}
"""The entries of the Edit menu that go to the part with the focus, and the action the part is asked for."""


def recent_entries(recent: Sequence[str]) -> list[Entry]:
    """The submenu of the recently opened config directories (none without any)."""
    if not recent:
        return []
    return [submenu("Open recen&t", [entry(f"{RECENT_PREFIX}{index}", escape(path)) for index, path in enumerate(recent)])]


def file_menu(recent: Sequence[str] = ()) -> Entry:
    """:param recent: the config directories that File > Open recent offers"""
    return menu(
        "file",
        "&File",
        [
            entry(OPEN_DIR, "&Open config directory…", "Ctrl+O", description="Edit the files of another config directory"),
            *recent_entries(recent),
            SEPARATOR,
            entry(SAVE, "&Save", Std.Save, description="Write the changes of the draft into the .jsonl files"),
            entry(REVERT, "&Revert", description="Discard the changes of the draft and load the files again"),
            SEPARATOR,
            entry(
                DEPLOY,
                "&Deploy",
                description="Upload the saved files to the plate, like the deploy command of the CLI. "
                "Unsaved changes of the draft are not deployed",
            ),
            entry(
                DEPLOY_PURGE,
                "Deploy and remove &other files…",
                description="Deploy, and delete the files on the plate that the deploy doesn't upload (they are listed first)",
            ),
            SEPARATOR,
            entry(RELOAD, "Reload &devices", "Ctrl+R", description="Read the config directory again"),
            SEPARATOR,
            entry(QUIT, "&Quit", Std.Quit),
        ],
    )


def edit_menu() -> Entry:
    return menu(
        "edit",
        "&Edit",
        [
            entry(UNDO, "&Undo", Std.Undo),
            entry(REDO, "&Redo", Std.Redo),
            SEPARATOR,
            entry(
                EDIT_MODE,
                "&Edit mode",
                "Ctrl+E",
                description="On: select, move and change objects. Off: interact with the page like on the plate",
                checkable=True,
            ),
            entry(
                SNAP,
                "S&nap",
                "Ctrl+G",
                description="Snap to the grid and to other objects (hold Alt to move freely)",
                checkable=True,
            ),
            entry(
                RESET_INTERACTIONS,
                "Rese&t interactions",
                description="Put the objects back as the files say: what touching them changed is forgotten",
            ),
            SEPARATOR,
            entry(CUT, "Cu&t", Std.Cut),
            entry(COPY, "&Copy", Std.Copy),
            entry(
                PASTE, "&Paste", Std.Paste, description="Paste the copied objects where the mouse is, or next to the originals"
            ),
            entry(DUPLICATE, "&Duplicate", "Ctrl+D"),
            entry(REMOVE, "Re&move", "Del"),
        ],
    )


def page_menu() -> Entry:
    return menu(
        "page",
        "&Page",
        [
            entry(PAGE_PREVIOUS, "&Previous page", "Alt+Left"),
            entry(PAGE_NEXT, "&Next page", "Alt+Right"),
            SEPARATOR,
            entry(PLATE_CLEAR, "&Clear page", description="Delete the objects of the page on the plate"),
        ],
    )


def plate_menu() -> Entry:
    return menu(
        "plate",
        "P&late",
        [
            entry(
                PLATE_LIVE,
                "&Live preview",
                description="Send the draft to the plate while editing (nothing is stored on it)",
                checkable=True,
            ),
            entry(
                PLATE_RESTORE,
                "&Restore plate",
                description="Rebuild the pages from the files on the plate, like a restart",
            ),
            SEPARATOR,
            entry(
                DEPLOY,
                "&Deploy",
                description="Upload the saved files to the plate, like the deploy command of the CLI",
            ),
        ],
    )


def view_menu(views: Sequence[tuple[str, str]]) -> Entry:
    return menu(
        "view",
        "&View",
        [
            entry(ZOOM_IN, "Zoom &in", "Ctrl++", "Ctrl+="),
            entry(ZOOM_OUT, "Zoom &out", "Ctrl+-"),
            entry(
                ZOOM_FIT,
                "&Fit to window",
                "Ctrl+0",
                description="Keep the whole plate in view as the window changes its size",
                checkable=True,
            ),
            SEPARATOR,
            entry(UI_ZOOM_IN, "Zoom &UI in", "Ctrl+Shift++", "Ctrl+Shift+=", description="Make the whole window larger"),
            entry(UI_ZOOM_OUT, "Zoo&m UI out", "Ctrl+Shift+-", description="Make the whole window smaller"),
            entry(UI_ZOOM_RESET, "Reset UI &zoom", "Ctrl+Shift+0", description="Show the window at 100 %"),
            SEPARATOR,
            *tool_window_entries(views),
            SEPARATOR,
            submenu(
                "&Theme",
                [entry(THEME_DARK, "&Dark", checkable=True), entry(THEME_LIGHT, "&Light", checkable=True)],
            ),
        ],
    )


def help_menu() -> Entry:
    return menu(
        "help",
        "&Help",
        [
            entry(KEYS, "&Keyboard shortcuts", "F1", description="The keys of the window"),
            SEPARATOR,
            entry(ABOUT, "&About openhasp-config-manager", description="Version, license and where to find the project"),
        ],
    )


def window_menus(views: Sequence[tuple[str, str]], recent: Sequence[str] = ()) -> list[Entry]:
    """
    The menus of the window (`docs/development/qt-quick-phase-1b.md`, §3); `views` are the tool windows (name, title) in the order of the View menu,
    `recent` the config directories of File > Open recent.
    """
    return [file_menu(recent), edit_menu(), page_menu(), plate_menu(), view_menu(views), help_menu()]

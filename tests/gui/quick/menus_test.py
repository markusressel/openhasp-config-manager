"""The menus as data (`window/menus.py`) and what their entries do (`window/commands.py`)."""

import pytest
from PyQt6.QtCore import QObject, pyqtSignal

from openhasp_config_manager.gui.quick.window.commands import Commands
from openhasp_config_manager.gui.quick.window.menus import SEPARATOR, entry, flat, menu, shortcuts, submenu, window_menus

KEYS = {"id", "text", "label", "mnemonic", "keys", "shortcut", "description", "checkable"}


def test_an_entry_has_every_key_qml_reads():
    save = entry("save", "&Save", "Ctrl+S", "Ctrl+Shift+S", description="Writes the files")

    assert save.keys() == KEYS
    assert (save["label"], save["mnemonic"], save["keys"], save["shortcut"]) == (
        "Save",
        "s",
        ["Ctrl+S", "Ctrl+Shift+S"],
        "Ctrl+S",
    )
    assert SEPARATOR.keys() >= KEYS - {"checkable"}
    assert submenu("&Theme", []).keys() >= KEYS - {"checkable"}


def test_the_entries_and_the_shortcuts_of_the_menus():
    menus = [
        menu("file", "&File", [entry("save", "&Save", "Ctrl+S"), SEPARATOR, entry("quit", "&Quit")]),
        menu("view", "&View", [submenu("&Theme", [entry("theme.dark", "Dark", checkable=True)])]),
    ]

    assert [item["id"] for item in flat(menus)] == ["save", "quit", "theme.dark"]
    assert shortcuts(menus) == [{"id": "save", "sequence": "Ctrl+S"}]


def test_the_view_menu_has_the_tool_windows():
    menus = window_menus([("devices_dock", "Devices"), ("logs_dock", "Logs")])

    ids = [item["id"] for item in flat(menus)]
    assert ids == ["tool.devices_dock", "tool.logs_dock", "rails", "layout.reset"]
    assert shortcuts(menus)[:2] == [
        {"id": "tool.devices_dock", "sequence": "Alt+1"},
        {"id": "tool.logs_dock", "sequence": "Alt+2"},
    ]


class _State(QObject):
    changed = pyqtSignal()


def test_commands_say_for_every_entry_whether_it_is_enabled_and_checked(qapp):
    commands = Commands()
    commands.set_menus([menu("view", "&View", [entry("a", "A", checkable=True), entry("b", "B"), entry("later", "Later")])])
    state = _State()
    on = {"a": False}
    ran: list[str] = []
    commands.add("a", lambda: on.update(a=not on["a"]), checked=lambda: on["a"])
    commands.add("b", lambda: ran.append("b"), enabled=lambda: on["a"])
    commands.add("button", lambda: None)
    commands.refresh_on(state.changed)

    # complete: also an entry no command is registered for (off), and a command of no entry (a button's)
    assert commands.enabledMap == {"a": True, "b": False, "later": False, "button": True}
    assert commands.checkedMap == {"a": False, "b": False, "later": False, "button": False}

    # an entry that is off does nothing
    commands.trigger("b")
    assert ran == []

    # a trigger asks again
    commands.trigger("a")
    assert commands.checkedMap["a"] is True
    assert commands.enabledMap["b"] is True

    # so does a signal of the state
    on["a"] = False
    state.changed.emit()
    assert commands.checkedMap["a"] is False

    with pytest.raises(ValueError):
        commands.add("a", lambda: None)

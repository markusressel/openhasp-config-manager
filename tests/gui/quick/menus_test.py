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

    [view] = [item for item in menus if item["id"] == "view"]
    ids = [item["id"] for item in flat([view])]
    assert ids == [
        "zoom.in",
        "zoom.out",
        "zoom.fit",
        "ui_zoom.in",
        "ui_zoom.out",
        "ui_zoom.reset",
        "tool.devices_dock",
        "tool.logs_dock",
        "rails",
        "layout.reset",
        "theme.dark",
        "theme.light",
    ]
    assert {"id": "tool.devices_dock", "sequence": "Alt+1"} in shortcuts(menus)
    assert {"id": "tool.logs_dock", "sequence": "Alt+2"} in shortcuts(menus)


def test_the_menus_keep_the_keys_of_the_widget_window():
    menus = window_menus([("devices_dock", "Devices")])

    assert [item["label"] for item in menus] == ["File", "Edit", "Page", "Plate", "View", "Help"]
    keys = {item["id"]: item["keys"] for item in flat(menus)}
    assert keys["save"] == ["Ctrl+S"] and keys["reload"] == ["Ctrl+R"]
    assert keys["edit_mode"] == ["Ctrl+E"] and keys["snap"] == ["Ctrl+G"]
    assert keys["undo"][0] == "Ctrl+Z" and "Ctrl+Shift+Z" in keys["redo"]
    assert keys["duplicate"] == ["Ctrl+D"] and keys["remove"] == ["Del"]
    assert keys["page.previous"] == ["Alt+Left"] and keys["page.next"] == ["Alt+Right"]
    assert keys["zoom.in"][0] == "Ctrl++" and keys["zoom.out"] == ["Ctrl+-"] and keys["zoom.fit"] == ["Ctrl+0"]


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


def test_an_ampersand_of_a_recent_directory_stays_in_its_label():
    from openhasp_config_manager.gui.quick.window.menus import escape, mnemonic, plain

    assert plain(escape("/home/me/R&D/configs")) == "/home/me/R&D/configs"
    assert mnemonic(escape("/home/me/R&D/configs")) == ""
    assert (plain("&Save"), mnemonic("&Save")) == ("Save", "s")
    assert (plain("Open recen&t"), mnemonic("Open recen&t")) == ("Open recent", "t")

// A menu made from the data of window/menus.py (`entries`): entries with their shortcut and the line under them,
// separators, and submenus (made the same way). What an entry does, and whether it is enabled or checked, `commands`
// says (window/commands.py). From xtouch-daemon.
import QtQuick
import QtQuick.Controls
import Ohcm

Menu {
    id: menu
    required property QtObject commands
    // closed by a click outside of it when the mouse is let go (a press on its title would close and open it again)
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnReleaseOutside
    property var entries: []
    /// whether a submenu of this menu shows (the keys Left and Right then belong to it)
    readonly property bool subOpen: {
        for (let i = 0; i < count; ++i) {
            const sub = menuAt(i)
            if (sub && sub.visible) return true
        }
        return false
    }

    // with its own `commands`, not the menu's: the items made when the menu first opened outlive it by a moment at the
    // end, in which their bindings would read the menu that is gone
    component EntryItem: MenuItem {
        required property var entry
        required property QtObject commands
        objectName: "menu_" + entry.id
        text: entry.label
        description: entry.description
        shortcutText: entry.shortcut
        checkable: entry.checkable
        checked: entry.checkable && commands.checkedMap[entry.id]
        enabled: commands.enabledMap[entry.id]
        // A checkable item flips `checked` by itself when it is triggered, which breaks the binding above. The
        // commands say if the entry is on, so the binding is made again.
        onTriggered: {
            if (entry.checkable) checked = Qt.binding(() => entry.checkable && commands.checkedMap[entry.id])
            commands.trigger(entry.id)
        }
    }

    // The entries are made by hand, not by an Instantiator: a menu holds items, separators and submenus (`addMenu`),
    // which no single delegate makes. A menu (no item) can't be their parent, and without a reference the garbage
    // collector of JavaScript would take them, so `made` holds them.
    property var made: []

    // made when the menu first opens: the window shows its first frame sooner
    property bool populated: false
    onAboutToShow: populate()
    function populate() {
        if (populated) return
        populated = true
        const submenu = Qt.createComponent("AppMenu.qml")
        for (const entry of entries) {
            if (entry.id === "-")
                menu.addItem(keep(separator.createObject(null)))
            else if (entry.entries) {
                const sub = submenu.createObject(menu, {commands: menu.commands, entries: entry.entries,
                                                        title: entry.label, objectName: "menu_" + entry.label})
                menu.addMenu(sub)
            }
            else
                menu.addItem(keep(item.createObject(null, {entry: entry, commands: menu.commands})))
        }
    }

    function keep(object) {
        made.push(object)
        return object
    }

    Component { id: separator; MenuSeparator {} }
    Component { id: item; EntryItem {} }
}

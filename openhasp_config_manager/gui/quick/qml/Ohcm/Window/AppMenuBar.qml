// The menus of the window (window/menus.py, through `commands`). A menu opens inside the window under its title: Alt
// and its letter opens it, the mouse over another title while one is open switches, Left and Right go to the next
// menu. From xtouch-daemon.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm

Chrome {
    id: bar
    required property QtObject commands
    /// the index of the menu that is open, -1 for none
    property int open: -1
    /// the menus, by the index of their title
    property var menuItems: []
    /// no key opens a menu (a modal question waits)
    property bool blocked: false

    objectName: "menuBar"
    implicitHeight: Theme.controlHeight + Theme.space.xs
    edge: "bottom"

    function toggle(index, byKey, wasOpen) {
        // a click on the title of the menu that is open closes it
        if (open === index || wasOpen) {
            menuItems[index].close()
            return
        }
        show(index, byKey)
    }
    function show(index, byKey) {
        if (open >= 0 && open !== index) menuItems[open].close()
        open = index
        menuItems[index].open()
        if (byKey) menuItems[index].currentIndex = 0
    }
    function step(by) {
        // the menus there are now: `menuItems` keeps those of menus that went when the menus change
        const count = commands.menus.length
        const next = (open + by + count) % count
        show(next, true)
    }
    function registerMenu(index, menu) {
        const found = menuItems.slice()
        found[index] = menu
        menuItems = found
    }

    RowLayout {
        anchors { fill: parent; leftMargin: Theme.space.xs; rightMargin: Theme.space.xs; bottomMargin: 1 }
        spacing: 0

        Repeater {
            model: bar.commands.menus
            delegate: ToolButton {
                id: title
                required property var modelData
                required property int index
                objectName: "menubar_" + modelData.id
                text: modelData.label
                focusPolicy: Qt.NoFocus
                checked: bar.open === index
                // the menu closes when the mouse is let go outside of it, also on its own title: it must not open again
                property bool wasOpen: false
                onPressed: wasOpen = bar.open === index
                onClicked: bar.toggle(index, false, wasOpen)
                onHoveredChanged: if (hovered && bar.open >= 0 && bar.open !== index) bar.show(index, false)
                Accessible.name: text

                AppMenu {
                    id: menuOfTitle
                    commands: bar.commands
                    entries: title.modelData.entries
                    y: title.height
                    objectName: "menu_" + title.modelData.id
                    onClosed: if (bar.open === title.index) bar.open = -1
                    Component.onCompleted: bar.registerMenu(title.index, menuOfTitle)
                }
            }
        }

        Item { Layout.fillWidth: true }
    }

    // Alt and the letter of a title opens its menu
    Repeater {
        model: bar.commands.menus
        delegate: Item {
            required property var modelData
            required property int index
            Shortcut {
                sequence: "Alt+" + modelData.mnemonic
                context: Qt.ApplicationShortcut
                enabled: !bar.blocked
                onActivated: bar.toggle(index, true)
            }
        }
    }
    // Left and Right go to the neighbouring menu, unless a submenu is open: it takes them
    Shortcut {
        sequence: "Left"
        enabled: bar.open >= 0 && !bar.menuItems[bar.open].subOpen
        context: Qt.ApplicationShortcut
        onActivated: bar.step(-1)
    }
    Shortcut {
        sequence: "Right"
        enabled: bar.open >= 0 && !bar.menuItems[bar.open].subOpen
        context: Qt.ApplicationShortcut
        onActivated: bar.step(1)
    }
}

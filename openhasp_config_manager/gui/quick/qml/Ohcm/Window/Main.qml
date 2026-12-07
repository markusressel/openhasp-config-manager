// The window: the menus on top, the status bar at the bottom, and between them the tool
// windows around the center (the tabs and the preview). `app` is the root of the backends (`gui/quick/app.py`); the
// shell (`app.shell`) says what the menus do, when the window may close, and opens the popover of the keys.
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

ApplicationWindow {
    id: window
    objectName: "main_window"
    required property QtObject app
    readonly property QtObject shell: app.shell

    // as far as the screen allows (`shell.attach` gives it the size of the last run)
    width: Math.min(Theme.windowSize.width, Screen.desktopAvailableWidth)
    height: Math.min(Theme.windowSize.height, Screen.desktopAvailableHeight)
    // room for the rails, the center and the open tool windows (smaller, the sides would cover the rails)
    minimumWidth: toolWindowArea.minimumWidth
    minimumHeight: appMenuBar.height + statusBar.height + toolWindowArea.minimumHeight
    visible: true
    title: shell.title

    // while a question of the window waits (`DialogHost`, modal) no key of the menus acts behind it: its field keeps
    // its own keys (Undo, Delete, ...)
    readonly property bool asking: app.dialogs.isOpen

    menuBar: AppMenuBar { id: appMenuBar; commands: window.app.commands; blocked: window.asking }
    footer: StatusBar { id: statusBar; app: window.app }

    onClosing: close => { if (!window.shell.closeAllowed()) close.accepted = false }
    Component.onCompleted: shell.attach(window, Theme.backend)

    Connections {
        target: window.shell
        function onCloseRequested() { window.close() }
        function onKeysRequested() {
            keysLoader.active = true
            keysLoader.item.open()
        }
        function onAboutRequested() {
            aboutLoader.active = true
            aboutLoader.item.open()
        }
    }

    // the keys of the menus, wherever the focus is in the application (not while a question waits)
    Instantiator {
        model: window.app.commands.shortcuts
        delegate: Shortcut {
            required property var modelData
            objectName: "shortcut_" + modelData.id
            sequence: modelData.sequence
            context: Qt.ApplicationShortcut
            enabled: !window.asking && window.app.commands.enabledMap[modelData.id] === true
            onActivated: window.app.commands.trigger(modelData.id)
        }
    }

    // opened by a key or Help, under the menus; a press on the menu bar closes it too. Made when it first opens: it
    // holds a label for every key of the window
    Loader {
        id: keysLoader
        active: false
        sourceComponent: KeysPopover { anchor: appMenuBar; shell: window.shell }
    }
    Loader {
        id: aboutLoader
        active: false
        sourceComponent: AboutPopover { anchor: appMenuBar; shell: window.shell }
    }
    DialogHost { dialogs: window.app.dialogs }

    ToolWindowArea {
        id: toolWindowArea
        anchors.fill: parent
        app: window.app

        CenterArea {
            anchors.fill: parent
            app: window.app
        }
    }
}

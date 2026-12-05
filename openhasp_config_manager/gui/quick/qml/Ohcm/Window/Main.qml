// The window in Qt Quick (`OHCM_GUI=quick`): the menus, the tool windows around the center, and a placeholder in the
// center until the tabs and the preview arrive. `app` is the root of the backends (`gui/quick/app.py`).
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

ApplicationWindow {
    id: window
    objectName: "main_window"
    required property QtObject app

    // as far as the screen allows
    width: Math.min(Theme.size.windowWidth, Screen.desktopAvailableWidth)
    height: Math.min(Theme.size.windowHeight, Screen.desktopAvailableHeight)
    // room for the rails, the center and the open tool windows (smaller, the sides would cover the rails)
    minimumWidth: toolWindowArea.minimumWidth
    minimumHeight: appMenuBar.height + toolWindowArea.minimumHeight
    visible: true
    title: "openHASP Config Manager"

    menuBar: AppMenuBar { id: appMenuBar; commands: window.app.commands }

    // the keys of the menus, wherever the focus is in the application
    Instantiator {
        model: window.app.commands.shortcuts
        delegate: Shortcut {
            required property var modelData
            objectName: "shortcut_" + modelData.id
            sequence: modelData.sequence
            context: Qt.ApplicationShortcut
            enabled: window.app.commands.enabledMap[modelData.id]
            onActivated: window.app.commands.trigger(modelData.id)
        }
    }

    ToolWindowArea {
        id: toolWindowArea
        anchors.fill: parent
        app: window.app

        Item {
            anchors.fill: parent
            Column {
                objectName: "center_placeholder"
                x: Math.round((parent.width - width) / 2)
                y: Math.round((parent.height - height) / 2)
                spacing: Theme.space.s

                Icon {
                    x: Math.round((parent.width - width) / 2)
                    name: "tablet-dashboard"
                    size: Theme.iconSize.xlarge
                    color: Theme.colors.text_muted
                }
                Label {
                    x: Math.round((parent.width - width) / 2)
                    width: Math.ceil(implicitWidth)
                    height: Math.ceil(implicitHeight)
                    text: "The window in Qt Quick is being built"
                    font.pointSize: Theme.fontSize.section
                }
                Label {
                    objectName: "config_dir"
                    x: Math.round((parent.width - width) / 2)
                    width: Math.ceil(implicitWidth)
                    height: Math.ceil(implicitHeight)
                    text: window.app.configDir
                    color: Theme.colors.text_muted
                }
            }
        }
    }
}

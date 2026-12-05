// The window in Qt Quick (`OHCM_GUI=quick`): a placeholder until the shell (tool window rails, menus, status bar,
// dialogs) and the parts arrive. `app` is the root of the backends (`gui/quick/app.py`).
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
    visible: true
    title: "openHASP Config Manager"

    Column {
        objectName: "placeholder"
        anchors.centerIn: parent
        spacing: Theme.space.s

        Icon {
            anchors.horizontalCenter: parent.horizontalCenter
            name: "tablet-dashboard"
            size: Theme.iconSize.xlarge
            color: Theme.colors.text_muted
        }
        Label {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "The window in Qt Quick is being built"
            font.pointSize: Theme.fontSize.section
        }
        Label {
            objectName: "config_dir"
            anchors.horizontalCenter: parent.horizontalCenter
            text: window.app.configDir
            color: Theme.colors.text_muted
        }
    }
}

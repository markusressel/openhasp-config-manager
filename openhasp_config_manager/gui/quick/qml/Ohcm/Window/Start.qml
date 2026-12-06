// The window without a config directory (`gui/quick/launch.py`): Open config directory… and the directories opened
// recently, with why the last one couldn't be opened. `start` (`StartScreen`) decides; opening one replaces this window.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

ApplicationWindow {
    id: window
    objectName: "start_window"
    required property QtObject start

    width: Math.min(Theme.windowSize.width, Screen.desktopAvailableWidth)
    height: Math.min(Theme.windowSize.height, Screen.desktopAvailableHeight)
    visible: true
    title: "openhasp-config-manager"

    ColumnLayout {
        id: column
        x: Math.round((parent.width - width) / 2)
        y: Math.round((parent.height - height) / 2)
        width: Math.min(Math.round(parent.width - 2 * Theme.space.xl), Theme.size.dialogWidth)
        spacing: Theme.space.s

        Icon {
            Layout.alignment: Qt.AlignHCenter
            name: "folder-cog-outline"
            size: Theme.iconSize.xlarge
            color: Theme.colors.text_muted
        }
        Label {
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            text: "Open a config directory"
            font.pointSize: Theme.fontSize.section
            font.bold: true
        }
        Label {
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            text: "A folder with a devices folder in it, one folder per plate (see the README, \"Folder Structure\")."
            color: Theme.colors.text_muted
        }
        BannerReveal {
            Layout.fillWidth: true
            bannerName: "start_problem"
            shown: window.start.problem !== ""
            tone: "bad"
            text: window.start.problem
        }
        Button {
            objectName: "start_open"
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: Theme.space.s
            text: "Open config directory…"
            icon.source: "image://icon/folder-open-outline"
            highlighted: true
            focus: true
            onClicked: window.start.browse()
        }
        SectionHeader {
            Layout.fillWidth: true
            Layout.topMargin: Theme.space.l
            visible: window.start.recent.length > 0
            text: "Recent"
        }
        Repeater {
            model: window.start.recent
            ItemDelegate {
                required property var modelData
                required property int index
                objectName: "start_recent_" + index
                Layout.fillWidth: true
                text: modelData.text
                icon.source: "image://icon/folder-outline"
                focusPolicy: Qt.StrongFocus
                highlighted: activeFocus
                onClicked: window.start.open(modelData.path)
                Keys.onReturnPressed: clicked()
                Keys.onEnterPressed: clicked()
            }
        }
    }
}

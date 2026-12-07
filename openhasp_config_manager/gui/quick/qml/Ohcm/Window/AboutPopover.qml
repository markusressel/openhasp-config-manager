// Help > About: the icon, name, version and description of the app, its license, where to find it, and what it runs on
// (`app.shell.about`).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Popover {
    id: popover
    required property QtObject shell
    readonly property var about: shell.about

    objectName: "aboutPopover"
    preferredWidth: Theme.size.dialogWidth

    content: ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.space.s

        Image {
            objectName: "about_icon"
            Layout.alignment: Qt.AlignHCenter
            source: popover.about.icon
            sourceSize: Qt.size(Theme.size.appIcon, Theme.size.appIcon)
        }
        Label {
            objectName: "about_name"
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            text: popover.about.name
            font.pointSize: Theme.fontSize.section
            font.bold: true
            wrapMode: Text.Wrap
        }
        Label {
            objectName: "about_version"
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            text: "Version " + popover.about.version
            color: Theme.colors.text_muted
        }
        Label {
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            text: popover.about.description
            wrapMode: Text.Wrap
        }
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: Theme.space.s
            spacing: Theme.space.s
            Button {
                objectName: "about_homepage"
                text: "GitHub"
                icon.source: "image://icon/github"
                onClicked: Qt.openUrlExternally(popover.about.homepage)
            }
            Button {
                objectName: "about_issues"
                text: "Report an issue"
                icon.source: "image://icon/bug-outline"
                onClicked: Qt.openUrlExternally(popover.about.issues)
            }
        }
        Label {
            Layout.fillWidth: true
            Layout.topMargin: Theme.space.s
            horizontalAlignment: Text.AlignHCenter
            text: "License: " + popover.about.license
            color: Theme.colors.text_muted
            font.pointSize: Theme.fontSize.caption
        }
        // selectable, for a bug report
        SelectableText {
            objectName: "about_runtime"
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            text: popover.about.name + " " + popover.about.version + " · " + popover.about.runtime
            color: Theme.colors.text_muted
            font.pointSize: Theme.fontSize.caption
        }
    }
}

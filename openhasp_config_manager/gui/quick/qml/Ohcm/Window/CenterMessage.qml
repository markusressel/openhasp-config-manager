// What the center shows instead of the preview (`app.tabs.message`, the port of the widgets' `MessagePanel`): the
// devices loading, an error with Retry, no devices, or which device to choose. `kind` "loading" shows a clock.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Item {
    id: center
    required property QtObject tabs
    readonly property var message: tabs.message

    objectName: "centerMessage"

    ColumnLayout {
        id: column
        x: Math.round((parent.width - width) / 2)
        y: Math.round((parent.height - height) / 2)
        width: Math.min(Math.round(parent.width - 2 * Theme.space.xl), Theme.size.dialogWidth)
        spacing: Theme.space.s

        Icon {
            Layout.alignment: Qt.AlignHCenter
            readonly property string shown: center.message.icon !== "" ? center.message.icon
                                            : center.message.kind === "loading" ? "progress-clock" : ""
            visible: shown !== ""
            name: shown
            size: Theme.iconSize.xlarge
            color: center.message.kind === "error" ? Theme.colors.error : Theme.colors.text_muted
        }
        Label {
            objectName: "centerMessage_title"
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            text: center.message.title
            font.pointSize: Theme.fontSize.section
            font.bold: true
        }
        Label {
            objectName: "centerMessage_text"
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            visible: text !== ""
            text: center.message.text
            color: Theme.colors.text_muted
        }
        Row {
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: Theme.space.s
            spacing: Theme.space.s
            Repeater {
                model: center.message.actions
                Button {
                    required property var modelData
                    objectName: "centerMessage_" + modelData.id
                    text: modelData.text
                    icon.source: modelData.icon !== "" ? "image://icon/" + modelData.icon : ""
                    highlighted: true
                    onClicked: center.tabs.messageAction(modelData.id)
                }
            }
        }
    }
}

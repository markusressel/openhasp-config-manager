// What a deployment of a device failed on (`app.draftActions.deployProblems`, rows `{severity, message, location, path,
// line, includedAt, hints}`): every error, where it is (a button that opens the file at its line), where it was
// included from, and how to fix it. Nothing was uploaded; the card stays until it is closed or the next deployment.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Card {
    id: card
    required property QtObject app
    readonly property QtObject draftActions: app.draftActions

    problem: true
    padding: Theme.space.s

    RowLayout {
        width: parent.width
        spacing: Theme.space.xs
        Label {
            objectName: "deployProblemsTitle"
            Layout.fillWidth: true
            text: "Can't deploy " + card.draftActions.deployProblemsDevice
            font.bold: true
            elide: Text.ElideRight
        }
        IconButton {
            objectName: "deployProblemsClose"
            implicitWidth: Theme.size.pillHeight
            implicitHeight: Theme.size.pillHeight
            iconName: "close"
            round: true
            tip: "Close the problems of the deployment"
            icon.width: Theme.iconSize.small
            icon.height: Theme.iconSize.small
            onClicked: card.draftActions.clearDeployProblems()
        }
    }
    Label {
        width: parent.width
        text: "Nothing was uploaded: its files can't be processed. Fix the errors below, then deploy again."
        wrapMode: Text.Wrap
        color: Theme.colors.text_muted
        font.pointSize: Theme.fontSize.caption
    }

    AnimatedList {
        objectName: "deployProblemsList"
        width: parent.width
        spacing: Theme.space.s
        model: card.draftActions.deployProblems
        delegate: RowLayout {
            id: problem
            required property string key
            required property var row
            width: ListView.view.width
            spacing: Theme.space.xs

            Icon {
                Layout.alignment: Qt.AlignTop
                Layout.topMargin: Theme.space.xxs
                name: problem.row.severity === "warning" ? "alert-outline" : "alert-circle"
                size: Theme.iconSize.medium
                color: problem.row.severity === "warning" ? Theme.colors.warning : Theme.colors.error
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: Theme.space.xxs
                Label {
                    objectName: "deployProblem_" + problem.key
                    Layout.fillWidth: true
                    text: problem.row.message
                    wrapMode: Text.Wrap
                }
                // where it is: opens the file at the line
                Button {
                    id: location
                    objectName: "deployProblemLocation_" + problem.key
                    text: problem.row.location
                    visible: problem.row.path !== ""
                    flat: true
                    padding: 0
                    leftPadding: 0
                    rightPadding: 0
                    implicitHeight: Math.ceil(contentItem.implicitHeight)
                    Layout.maximumWidth: parent.width
                    contentItem: Label {
                        text: location.text
                        color: Theme.colors.accent
                        font.underline: true
                        elide: Text.ElideMiddle
                    }
                    background: Rectangle {
                        color: "transparent"
                        radius: Theme.radius.small
                        border.width: location.visualFocus ? Theme.focusWidth : 0
                        border.color: Theme.colors.focus
                    }
                    ToolTip.visible: hovered
                    ToolTip.delay: Theme.tipDelay
                    ToolTip.text: "Open the file at this line"
                    onClicked: card.app.devices.reveal(problem.row.path, problem.row.line)
                }
                Label {
                    visible: problem.row.includedAt !== ""
                    Layout.fillWidth: true
                    text: "Included at " + problem.row.includedAt
                    wrapMode: Text.Wrap
                    color: Theme.colors.text_muted
                    font.pointSize: Theme.fontSize.caption
                }
                Repeater {
                    model: problem.row.hints
                    Label {
                        required property string modelData
                        Layout.fillWidth: true
                        text: "• " + modelData
                        wrapMode: Text.Wrap
                        color: Theme.colors.text_muted
                    }
                }
            }
        }
    }
}

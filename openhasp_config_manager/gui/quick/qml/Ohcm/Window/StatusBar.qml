// The status bar (`app.statusBar`, window/status.py): from the left the last operation (in the color of its role) and
// its progress, then the mark of unsaved changes, the page, the device of the active tab and the connection to its
// plate as a pill. A click on the pill sends the pages again that are out of sync with the plate.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Chrome {
    id: footer
    required property QtObject app
    readonly property QtObject status: app.statusBar

    objectName: "statusBar"
    edge: "top"
    implicitHeight: Theme.controlHeight

    RowLayout {
        anchors { fill: parent; leftMargin: Theme.space.m; rightMargin: Theme.space.s; topMargin: 1 }
        spacing: Theme.space.m

        // one line, elided: the bar keeps its height and the pills at its right; the tip shows a long or several lines
        FadeText {
            id: operation
            objectName: "status_operation"
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            clip: true
            text: footer.status.operation.text
            color: footer.status.operation.role === "error" ? Theme.colors.error
                 : footer.status.operation.role === "success" ? Theme.colors.success : Theme.colors.text_muted
            font.pointSize: Theme.fontSize.caption
            elide: Text.ElideRight
            HoverHandler { id: operationHover }
            ToolTip.visible: operationHover.hovered && (footer.status.operation.details !== "" || operation.implicitWidth > operation.width)
            ToolTip.delay: Theme.tipDelay
            ToolTip.text: footer.status.operation.details !== "" ? footer.status.operation.details : footer.status.operation.text
        }
        // the progress of what runs: a track, filled as far as it is; while nobody says how far, it pulses
        Rectangle {
            id: progress
            objectName: "status_progress"
            readonly property var values: footer.status.progress
            visible: values.shown
            Layout.preferredWidth: Theme.size.sliderLength
            Layout.preferredHeight: Theme.size.sliderTrack
            radius: height / 2
            color: Theme.colors.control_border
            Rectangle {
                height: parent.height
                radius: parent.radius
                color: Theme.colors.accent
                width: progress.values.total > 0
                       ? Math.round(parent.width * Math.min(1, progress.values.value / progress.values.total)) : parent.width
                SequentialAnimation on opacity {
                    running: progress.visible && progress.values.total === 0 && Theme.motion
                    loops: Animation.Infinite
                    NumberAnimation { from: 1; to: Theme.disabledOpacity; duration: Theme.pulse }
                    NumberAnimation { from: Theme.disabledOpacity; to: 1; duration: Theme.pulse }
                }
            }
        }
        Label {
            objectName: "status_dirty"
            visible: footer.status.dirty
            text: "Modified"
            color: Theme.colors.warning
            font.pointSize: Theme.fontSize.caption
            ToolTip.visible: dirtyHover.hovered
            ToolTip.delay: Theme.tipDelay
            ToolTip.text: "The draft differs from the files on disk. Changes are kept until the app is closed."
            HoverHandler { id: dirtyHover }
        }
        Label {
            objectName: "status_page"
            visible: text !== ""
            text: footer.status.page
            color: Theme.colors.text_muted
            font.pointSize: Theme.fontSize.caption
        }
        Label {
            objectName: "status_device"
            text: footer.status.device
            color: Theme.colors.text_muted
            font.pointSize: Theme.fontSize.caption
        }
        Pill {
            objectName: "status_connection"
            visible: footer.status.connection.shown
            clickable: footer.status.connection.clickable
            tone: footer.status.connection.tone
            iconName: "circle"
            text: footer.status.connection.text
            ToolTip.visible: hovered && footer.status.connection.details !== ""
            ToolTip.delay: Theme.tipDelay
            ToolTip.text: footer.status.connection.details
            onClicked: footer.status.connectionClicked()
        }
    }
}

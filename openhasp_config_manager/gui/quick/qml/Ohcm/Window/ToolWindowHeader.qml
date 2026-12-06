// The header of a tool window: its title, a button with the menu of the view (*Move to*, *Float*), one that floats it
// in a window of its own or docks it again, and one that closes it. A drag of the title moves a docked view: onto a
// rail to that place, out of the main window into a window of its own (`ToolWindowArea.viewDragStarted` and the rest,
// with points of the window).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Chrome {
    id: header
    required property Item area
    required property string name
    required property var row

    objectName: "toolHeader_" + name
    implicitHeight: Theme.size.toolHeader
    edge: "bottom"

    RowLayout {
        anchors { fill: parent; leftMargin: Theme.space.s; rightMargin: Theme.space.xxs; bottomMargin: 1 }
        spacing: Theme.space.xxs

        Label {
            objectName: "toolTitle_" + header.name
            Layout.fillWidth: true
            Layout.fillHeight: true
            verticalAlignment: Text.AlignVCenter
            text: header.row.title
            font.bold: true
            font.pointSize: Theme.fontSize.caption
            color: Theme.colors.text_muted
            elide: Text.ElideRight

            // a floating view moves with the title bar of its window
            HoverHandler {
                id: titleHover
                enabled: !header.row.floating
                cursorShape: drag.active ? Qt.ClosedHandCursor : Qt.OpenHandCursor
            }
            ToolTip.visible: titleHover.hovered && !drag.active
            ToolTip.text: header.area.tools.headerTip
            ToolTip.delay: Theme.tipDelay
            DragHandler {
                id: drag
                enabled: !header.row.floating
                target: null
                onActiveChanged: active ? header.area.viewDragStarted(header.name, centroid.scenePressPosition)
                                        : header.area.viewDropped(centroid.scenePosition)
                onCentroidChanged: if (active) header.area.viewDragMoved(centroid.scenePosition)
            }
        }
        // the buttons the part of the view gives its header (`toolWindows.provide_actions`): each runs a command
        Repeater {
            model: header.row.actions
            IconButton {
                required property var modelData
                readonly property QtObject commands: header.area.app.commands
                objectName: "toolAction_" + modelData.id
                implicitWidth: Theme.size.pillHeight
                implicitHeight: Theme.size.pillHeight
                iconName: checked ? modelData.checkedIcon : modelData.icon
                tip: modelData.tip
                checkable: false
                checked: commands.checkedMap[modelData.id] === true
                enabled: commands.enabledMap[modelData.id] === true
                icon.width: Theme.iconSize.medium
                icon.height: Theme.iconSize.medium
                onClicked: commands.trigger(modelData.id)
            }
        }
        IconButton {
            id: more
            objectName: "toolMore_" + header.name
            implicitWidth: Theme.size.pillHeight
            implicitHeight: Theme.size.pillHeight
            iconName: "dots-vertical"
            tip: "Move " + header.row.title + " to another place, or float it"
            icon.width: Theme.iconSize.medium
            icon.height: Theme.iconSize.medium
            onClicked: header.area.openMenu(header.name, more, 0, more.height)
        }
        IconButton {
            objectName: "toolFloat_" + header.name
            implicitWidth: Theme.size.pillHeight
            implicitHeight: Theme.size.pillHeight
            iconName: header.row.floating ? "dock-" + header.row.side : "open-in-new"
            tip: header.row.floating ? "Dock " + header.row.title + " in its place (" + header.row.label + ")"
                                     : "Float " + header.row.title + " in a window of its own"
            icon.width: Theme.iconSize.medium
            icon.height: Theme.iconSize.medium
            onClicked: header.area.toggleFloating(header.name)
        }
        IconButton {
            objectName: "toolHide_" + header.name
            implicitWidth: Theme.size.pillHeight
            implicitHeight: Theme.size.pillHeight
            iconName: "minus"
            tip: "Close " + header.row.title + ": its button on the rail opens it again"
            icon.width: Theme.iconSize.medium
            icon.height: Theme.iconSize.medium
            onClicked: header.area.tools.close(header.name)
        }
    }
}

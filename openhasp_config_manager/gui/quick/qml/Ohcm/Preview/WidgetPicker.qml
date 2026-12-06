// The object types that can be added to the page (the widget window's `OpenHASPWidgetPicker`), in Edit mode at the left
// of the preview: a button per type with its title and description, or only its icon while `compact`. The list scrolls
// where it is taller than the preview; its scroll bar covers no button.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

Item {
    id: picker
    required property QtObject preview
    property bool compact: false

    objectName: "widgetPicker"
    // the widest button (the buttons take the width of the column, so its own implicit width can't say it)
    readonly property real widest: {
        let widest = heading.implicitWidth
        for (let i = 0; i < types.count; i++) {
            const button = types.itemAt(i)
            if (button)
                widest = Math.max(widest, button.implicitWidth)
        }
        return widest
    }
    // the room at the right of the buttons: the margin, or the scroll bar (as wide as when it is used) where the list scrolls
    readonly property real barRoom: list.contentHeight > list.height
        ? Math.max(Theme.space.s, Theme.size.scrollBarActive + 2 * Theme.space.xxs) : Theme.space.s
    implicitWidth: Math.ceil(widest + Theme.space.s + barRoom)

    Label {
        id: heading
        x: Theme.space.s
        y: Theme.space.s
        text: picker.compact ? "Add" : "Add object"
        font.bold: true
        color: Theme.colors.text_muted
    }

    Flickable {
        id: list
        anchors.fill: parent
        anchors.topMargin: heading.y + heading.height + Theme.space.xs
        contentHeight: column.height + Theme.space.s
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}

        Column {
            id: column
            x: Theme.space.s
            width: list.width - Theme.space.s - picker.barRoom
            spacing: Theme.space.xxs

            Repeater {
                id: types
                model: picker.preview.widgetTypes
                delegate: ToolButton {
                    id: typeButton
                    required property var modelData
                    objectName: "addObject_" + modelData.type
                    width: column.width
                    enabled: picker.preview.canAdd
                    icon.source: "image://icon/" + modelData.icon
                    icon.width: Theme.iconSize.xlarge
                    icon.height: Theme.iconSize.xlarge
                    display: picker.compact ? AbstractButton.IconOnly : AbstractButton.TextBesideIcon
                    text: modelData.title
                    focusPolicy: Qt.TabFocus
                    Accessible.name: "Add a " + modelData.title.toLowerCase()
                    ToolTip.visible: hovered
                    ToolTip.text: "Add a " + modelData.title.toLowerCase() + " (" + modelData.type + ") to the page: "
                        + modelData.description.toLowerCase()
                    onClicked: picker.preview.addObject(modelData.type)
                    // Tab reaches a button below or above the visible part of the list: scroll it into view
                    onActiveFocusChanged: {
                        if (!activeFocus)
                            return
                        if (y < list.contentY)
                            list.contentY = Math.round(y)
                        else if (y + height > list.contentY + list.height)
                            list.contentY = Math.round(Math.min(y + height - list.height, list.contentHeight - list.height))
                    }

                    contentItem: Row {
                        spacing: Theme.space.s
                        Icon {
                            anchors.verticalCenter: parent.verticalCenter
                            name: typeButton.modelData.icon
                            size: Theme.iconSize.xlarge
                            color: typeButton.enabled ? Theme.colors.text : Theme.colors.text_muted
                        }
                        Column {
                            visible: !picker.compact
                            anchors.verticalCenter: parent.verticalCenter
                            Label {
                                text: typeButton.modelData.title
                                color: typeButton.enabled ? Theme.colors.text : Theme.colors.text_muted
                            }
                            Label {
                                text: typeButton.modelData.description
                                color: Theme.colors.text_muted
                                font.pointSize: Theme.fontSize.caption
                            }
                        }
                    }
                }
            }
        }
    }
}

// A segment per page under the page bar (the widget window's `PageIndicator`): the current one in the accent, the ones
// with objects brighter than the empty ones, the global page 0 an outline a bit apart. A click goes to its page.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

Row {
    id: indicator
    required property QtObject editor

    objectName: "pageIndicator"
    spacing: Theme.space.xxs
    height: Theme.space.s + Theme.space.xxs

    Repeater {
        model: indicator.editor.pageChoices
        delegate: Item {
            id: cell
            required property var modelData
            required property int index
            readonly property bool current: modelData.page === indicator.editor.page
            readonly property bool global: modelData.page === 0

            objectName: "pageSegment_" + modelData.page
            // the global page stands apart from the pages of the plate
            width: Theme.space.l + (global ? Theme.space.xs : 0)
            height: indicator.height

            Rectangle {
                width: Theme.space.l
                height: Theme.space.xs + Theme.space.xxs
                y: Math.round((cell.height - height) / 2)
                radius: height / 2
                color: cell.current ? Theme.colors.accent
                    : cell.global ? "transparent"
                    : cell.modelData.count > 0 ? Theme.colors.text_muted : Theme.colors.border
                border.width: cell.global && !cell.current ? Theme.borderWidth : 0
                border.color: Theme.colors.text_muted
                Behavior on color { ColorFade {} }
            }
            MouseArea {
                id: area
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: indicator.editor.goToPage(cell.modelData.page)
            }
            ToolTip.visible: area.containsMouse
            ToolTip.text: cell.modelData.count > 0
                ? cell.modelData.label + ": " + cell.modelData.count + (cell.modelData.count === 1 ? " object" : " objects")
                : cell.modelData.label + ": empty"
        }
    }
}

// A segment per page under the page bar (the widget window's `PageIndicator`): the current one in the accent, the ones
// with objects brighter than the empty ones, the global page 0 an outline a bit apart. A click goes to its page, also
// in the gap after it. With the keyboard it is one stop of Tab: Left and Right go to the page before and after, Home and
// End to the first and last.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

Row {
    id: indicator
    required property QtObject editor
    // the mouse never gives it the focus: with it, the keyboard is on the pages
    readonly property bool keyFocus: activeFocus

    objectName: "pageIndicator"
    spacing: Theme.space.xxs
    height: Theme.space.s + Theme.space.xxs
    activeFocusOnTab: true
    Accessible.role: Accessible.PageTabList
    Accessible.name: "Pages"

    function goToChoice(index) {
        const choices = editor.pageChoices
        if (choices.length > 0)
            editor.goToPage(choices[Math.max(0, Math.min(choices.length - 1, index))].page)
    }
    Keys.onLeftPressed: editor.stepPage(-1)
    Keys.onRightPressed: editor.stepPage(1)
    Keys.onPressed: event => {
        if (event.key === Qt.Key_Home) goToChoice(0)
        else if (event.key === Qt.Key_End) goToChoice(editor.pageChoices.length - 1)
        else return
        event.accepted = true
    }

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
                id: segment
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
            // the keyboard is on the pages: a ring around the current one
            Rectangle {
                objectName: "pageSegmentFocus"
                visible: cell.current && indicator.keyFocus
                anchors.centerIn: segment
                width: segment.width + 2 * Theme.focusWidth
                height: segment.height + 2 * Theme.focusWidth
                radius: height / 2
                color: "transparent"
                border.width: Theme.focusWidth
                border.color: Theme.colors.focus
            }
            MouseArea {
                id: area
                anchors.fill: parent
                // the gap after a segment is its own: every click on the bar hits a page
                anchors.rightMargin: cell.index < indicator.editor.pageChoices.length - 1 ? -indicator.spacing : 0
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: indicator.editor.goToPage(cell.modelData.page)
            }
            ToolTip.visible: area.containsMouse || (cell.current && indicator.keyFocus)
            ToolTip.text: cell.modelData.count > 0
                ? cell.modelData.label + ": " + cell.modelData.count + (cell.modelData.count === 1 ? " object" : " objects")
                : cell.modelData.label + ": empty"
        }
    }
}

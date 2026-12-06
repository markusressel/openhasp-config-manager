// The tabs of the open files (`app.code.files`): the name, a dot while it has unsaved changes, close; a middle click
// closes, a drag moves. A tab opened by selecting an object (a preview) is in italics until it is edited or opened.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Rectangle {
    id: bar
    required property QtObject code

    objectName: "fileTabs"
    implicitHeight: Theme.controlHeight
    color: Theme.colors.surface

    ListView {
        id: list
        objectName: "fileTabsList"
        anchors { fill: parent; leftMargin: Theme.space.xs; rightMargin: Theme.space.xs }
        orientation: ListView.Horizontal
        spacing: Theme.space.xxs
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        model: bar.code.files
        property int dropIndex: -1
        moveDisplaced: Transition { NumberAnimation { properties: "x"; duration: Theme.resize; easing.type: Easing.OutCubic } }

        delegate: AbstractButton {
            id: tab
            required property string key
            required property var row
            required property int index

            objectName: "fileTab_" + row.title
            focusPolicy: Qt.StrongFocus
            hoverEnabled: true
            height: list.height
            implicitWidth: Math.ceil(content.implicitWidth) + 2 * Theme.space.s
            padding: 0
            Accessible.name: row.title
            Accessible.role: Accessible.PageTab
            ToolTip.visible: hovered && !drag.active
            ToolTip.delay: Theme.tipDelay
            ToolTip.text: row.tooltip
            opacity: drag.active ? Theme.disabledOpacity : 1
            z: drag.active ? 1 : 0

            onClicked: bar.code.activate(key)
            Keys.onReturnPressed: bar.code.activate(key)
            Keys.onEnterPressed: bar.code.activate(key)
            Keys.onDeletePressed: bar.code.close(key)
            Keys.onShortcutOverride: event => event.accepted = event.key === Qt.Key_Delete

            background: Rectangle {
                radius: Theme.radius.small
                color: tab.row.current ? Theme.colors.sunken
                     : tab.hovered ? Theme.tint(Theme.colors.text, Theme.wash.hover) : "transparent"
                border.width: tab.visualFocus ? Theme.focusWidth : 0
                border.color: Theme.colors.focus
                Behavior on color { ColorFade {} }
                Rectangle {
                    visible: tab.row.current
                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
                    height: Theme.focusWidth
                    color: Theme.colors.accent
                }
            }

            contentItem: Item {
                RowLayout {
                    id: content
                    anchors { verticalCenter: parent.verticalCenter; left: parent.left; leftMargin: Theme.space.s }
                    spacing: Theme.space.xs
                    Label {
                        objectName: "fileTabTitle_" + tab.row.title
                        Layout.preferredWidth: Math.ceil(implicitWidth)
                        text: tab.row.title
                        font.italic: tab.row.preview
                        font.bold: tab.row.current
                        color: tab.row.current ? Theme.colors.text : Theme.colors.text_muted
                    }
                    Dot {
                        objectName: "fileTabDirty_" + tab.row.title
                        visible: tab.row.dirty
                        size: Theme.dot.small
                        hue: tab.row.conflict ? Theme.colors.warning : Theme.colors.text
                    }
                    IconButton {
                        objectName: "fileTabClose_" + tab.row.title
                        implicitWidth: Theme.size.pillHeight
                        implicitHeight: Theme.size.pillHeight
                        focusPolicy: Qt.NoFocus
                        iconName: "close"
                        round: true
                        tip: "Close " + tab.row.title
                        icon.width: Theme.iconSize.small
                        icon.height: Theme.iconSize.small
                        onClicked: bar.code.close(tab.key)
                    }
                }
            }

            TapHandler {
                acceptedButtons: Qt.MiddleButton
                onTapped: bar.code.close(tab.key)
            }
            DragHandler {
                id: drag
                target: null
                xAxis.enabled: true
                yAxis.enabled: false
                onActiveChanged: {
                    if (active) return
                    const to = list.dropIndex
                    list.dropIndex = -1
                    if (to >= 0 && to !== tab.index) bar.code.move(tab.index, to)
                }
                onCentroidChanged: {
                    if (!active) return
                    const p = tab.mapToItem(list.contentItem, centroid.position.x, tab.height / 2)
                    const at = list.indexAt(p.x, p.y)
                    list.dropIndex = at >= 0 ? at : (p.x < 0 ? 0 : list.count - 1)
                }
            }
        }
    }
    Divider { anchors.bottom: parent.bottom }
}

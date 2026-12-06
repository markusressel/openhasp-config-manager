// The tabs of the open devices and parts above the preview (`app.tabs.model`: rows `{title, dirty, severity, tone, live,
// tooltip, isPart}` by the tab's id), and at the right what the toolbar of the widget window had: Live preview, Clear
// page and Restore plate of the active tab's plate (`app.tabs.editor.plate`).
//
// A tab shows the connection to its plate as a dot in its tone (the broadcast icon while Live preview is on), its
// title, a mark while it has unsaved changes, and a close button. A click (or Space, Enter) activates it, a middle
// click closes it, a drag moves it to another place.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Chrome {
    id: bar
    required property QtObject app
    readonly property QtObject tabs: app.tabs
    readonly property QtObject plate: tabs.editor.plate

    objectName: "tabsBar"
    edge: "bottom"
    implicitHeight: Theme.controlHeight + Theme.space.xs
    // a narrow center: the plate's actions give way to their icons (and "Live"), so they fit and leave room for the tabs
    readonly property bool compact: width < Math.ceil(fullActions.implicitWidth) + Theme.size.menuTextWidth / 2

    // the actions with their labels, never shown: the width they need
    Row {
        id: fullActions
        visible: false
        spacing: Theme.space.xs
        Switch { text: "Live preview" }
        ToolButton { text: "Clear page"; icon.source: "image://icon/eraser" }
        ToolButton { text: "Restore plate"; icon.source: "image://icon/restore" }
    }

    RowLayout {
        anchors { fill: parent; leftMargin: Theme.space.xs; rightMargin: Theme.space.xs; bottomMargin: 1 }
        spacing: Theme.space.xs

        ListView {
            id: list
            objectName: "tabsList"
            Layout.fillWidth: true
            Layout.fillHeight: true
            orientation: ListView.Horizontal
            spacing: Theme.space.xxs
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: bar.tabs.model
            // the index the dragged tab would go to, -1 while none is dragged
            property int dropIndex: -1
            moveDisplaced: Transition { NumberAnimation { properties: "x"; duration: Theme.resize; easing.type: Easing.OutCubic } }

            delegate: AbstractButton {
                id: tab
                required property string key
                required property var row
                required property int index
                readonly property bool active: bar.tabs.activeId === key

                objectName: "tab_" + key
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

                onClicked: bar.tabs.activate(key)
                Keys.onReturnPressed: bar.tabs.activate(key)
                Keys.onEnterPressed: bar.tabs.activate(key)
                Keys.onDeletePressed: bar.tabs.close(key)
                // Delete is the tab's, not *Remove* of the Edit menu (an application shortcut, asked first)
                Keys.onShortcutOverride: event => event.accepted = event.key === Qt.Key_Delete

                background: Rectangle {
                    radius: Theme.radius.small
                    color: tab.active ? Theme.colors.surface
                         : tab.hovered ? Theme.tint(Theme.colors.text, Theme.wash.hover) : "transparent"
                    border.width: tab.visualFocus ? Theme.focusWidth : 0
                    border.color: Theme.colors.focus
                    Behavior on color { ColorFade {} }
                    // the active tab: a line in the accent at its bottom
                    Rectangle {
                        visible: tab.active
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
                        Dot {
                            objectName: "tabDot_" + tab.key
                            visible: !tab.row.live
                            hue: Theme.tone(tab.row.tone)
                        }
                        Icon {
                            objectName: "tabLive_" + tab.key
                            visible: tab.row.live
                            name: "broadcast"
                            size: Theme.iconSize.small
                            color: Theme.tone(tab.row.tone)
                        }
                        Icon {
                            visible: tab.row.isPart
                            name: "puzzle-outline"
                            size: Theme.iconSize.small
                            color: Theme.colors.text_muted
                        }
                        Label {
                            objectName: "tabTitle_" + tab.key
                            Layout.preferredWidth: Math.ceil(implicitWidth)
                            text: tab.row.title
                            font.bold: tab.active
                            color: tab.active ? Theme.colors.text : Theme.colors.text_muted
                        }
                        Dot {
                            objectName: "tabDirty_" + tab.key
                            visible: tab.row.dirty
                            size: Theme.dot.small
                            hue: Theme.colors.text
                        }
                        IconButton {
                            objectName: "tabClose_" + tab.key
                            implicitWidth: Theme.size.pillHeight
                            implicitHeight: Theme.size.pillHeight
                            focusPolicy: Qt.NoFocus
                            iconName: "close"
                            round: true
                            tip: "Close " + tab.row.title
                            icon.width: Theme.iconSize.small
                            icon.height: Theme.iconSize.small
                            onClicked: bar.tabs.close(tab.key)
                        }
                    }
                }

                TapHandler {
                    acceptedButtons: Qt.MiddleButton
                    onTapped: bar.tabs.close(tab.key)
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
                        if (to >= 0 && to !== tab.index) bar.tabs.move(tab.index, to)
                    }
                    onCentroidChanged: {
                        if (!active) return
                        const p = tab.mapToItem(list.contentItem, centroid.position.x, tab.height / 2)
                        const at = list.indexAt(p.x, p.y)
                        list.dropIndex = at >= 0 ? at : (p.x < 0 ? 0 : list.count - 1)
                    }
                }
            }

            // where the dragged tab goes
            Rectangle {
                objectName: "tabDropMark"
                readonly property Item target: list.dropIndex >= 0 ? list.itemAtIndex(list.dropIndex) : null
                visible: target !== null
                x: target ? Math.round(target.x - list.contentX) : 0
                width: Theme.focusWidth
                height: list.height
                color: Theme.colors.accent
            }
        }

        // the plate of the active tab (as the toolbar of the widget window)
        Switch {
            objectName: "livePreview"
            text: bar.compact ? "Live" : "Live preview"
            Accessible.name: "Live preview"
            enabled: bar.plate.canLive
            checked: bar.plate.live
            onToggled: {
                bar.plate.setLive(checked)
                // the plate says whether it is on (it may refuse, or ask): the switch follows it again
                checked = Qt.binding(() => bar.plate.live)
            }
            ToolTip.visible: hovered
            ToolTip.delay: Theme.tipDelay
            ToolTip.text: bar.compact ? "Live preview: " + bar.plate.tips.live : bar.plate.tips.live
        }
        ToolButton {
            objectName: "clearPage"
            text: "Clear page"
            display: bar.compact ? AbstractButton.IconOnly : AbstractButton.TextBesideIcon
            icon.source: "image://icon/eraser"
            enabled: bar.plate.canClear
            onClicked: bar.plate.clearPage()
            ToolTip.visible: hovered
            ToolTip.delay: Theme.tipDelay
            ToolTip.text: bar.compact ? "Clear page: " + bar.plate.tips.clear : bar.plate.tips.clear
        }
        ToolButton {
            objectName: "restorePlate"
            text: "Restore plate"
            display: bar.compact ? AbstractButton.IconOnly : AbstractButton.TextBesideIcon
            icon.source: "image://icon/restore"
            enabled: bar.plate.canRestore
            onClicked: bar.plate.restorePlate()
            ToolTip.visible: hovered
            ToolTip.delay: Theme.tipDelay
            ToolTip.text: bar.compact ? "Restore plate: " + bar.plate.tips.restore : bar.plate.tips.restore
        }
    }
}

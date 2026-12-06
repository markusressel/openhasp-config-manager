// The places a variable is used (`app.code.usages`, after a Ctrl+click on its key), to choose one: a card of the window
// at the click, with the file, the line and the code of each place, and the lines around the highlighted one beside the
// list. Up/Down move, Enter opens, Esc closes; a click opens one, a press outside closes.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Item {
    id: root
    required property QtObject code
    // the item the `x` and `y` of the usages are in (the text of the current editor)
    property Item textItem: null
    readonly property var state: code.usages
    readonly property Item stage: Overlay.overlay

    parent: stage
    anchors.fill: parent
    z: 10
    visible: state.shown
    onVisibleChanged: if (visible) { list.currentIndex = 0; list.forceActiveFocus() }

    readonly property point where: {
        void state.x; void state.y
        return textItem && stage && state.shown ? textItem.mapToItem(stage, state.x, state.y) : Qt.point(0, 0)
    }

    MouseArea {
        anchors.fill: parent
        onPressed: mouse => { root.code.closeUsages(); mouse.accepted = false }
    }

    FontMetrics { id: metrics; font.family: root.code.fontFamily; font.pointSize: root.code.fontSize }

    Card {
        id: card
        objectName: "usagesPopover"
        readonly property int rowHeight: Math.ceil(2 * metrics.height + Theme.space.xs)
        width: Math.min(2 * Theme.size.menuTextWidth + 3 * padding, root.width - 2 * Theme.space.s)
        x: Math.round(Math.max(Theme.space.s, Math.min(root.where.x, root.width - width - Theme.space.s)))
        y: Math.round(root.where.y + metrics.height + height + Theme.space.xs <= root.height
                      ? root.where.y + metrics.height + Theme.space.xs : Math.max(Theme.space.s, root.where.y - height - Theme.space.xs))

        Label {
            text: root.state.title ?? ""
            font.bold: true
        }
        RowLayout {
            width: card.width - 2 * card.padding
            spacing: Theme.space.s
            ListView {
                id: list
                objectName: "usagesList"
                Layout.preferredWidth: Math.round((card.width - 2 * card.padding) / 2)
                Layout.preferredHeight: Math.min(count, 8) * card.rowHeight
                clip: true
                model: root.state.items ?? []
                highlightMoveDuration: 0
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { }
                Keys.onReturnPressed: root.code.chooseUsage(currentIndex)
                Keys.onEnterPressed: root.code.chooseUsage(currentIndex)
                Keys.onEscapePressed: root.code.closeUsages()
                delegate: Rectangle {
                    id: usage
                    required property var modelData
                    required property int index
                    objectName: "usage_" + index
                    width: list.width
                    height: card.rowHeight
                    radius: Theme.radius.small
                    color: index === list.currentIndex ? Theme.colors.accent_tint
                         : usageMouse.containsMouse ? Theme.tint(Theme.colors.text, Theme.layer.hover) : "transparent"
                    Column {
                        x: Theme.space.s
                        width: parent.width - 2 * Theme.space.s
                        anchors.verticalCenter: parent.verticalCenter
                        Label {
                            width: parent.width
                            text: usage.modelData.file + ":" + usage.modelData.position
                            color: Theme.colors.text_muted
                            font.pointSize: Theme.fontSize.caption
                            elide: Text.ElideMiddle
                        }
                        Text {
                            width: parent.width
                            text: usage.modelData.code
                            font: metrics.font
                            color: Theme.colors.text
                            elide: Text.ElideRight
                        }
                    }
                    MouseArea {
                        id: usageMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        onEntered: list.currentIndex = usage.index
                        onClicked: root.code.chooseUsage(usage.index)
                    }
                }
            }
            Rectangle {
                id: preview
                objectName: "usagePreview"
                readonly property var item: (root.state.items ?? [])[list.currentIndex]
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: Theme.colors.sunken
                radius: Theme.radius.small
                clip: true
                Rectangle {
                    visible: preview.item !== undefined
                    y: Math.round(Theme.space.xs + (preview.item ? preview.item.previewLine : 0) * metrics.lineSpacing)
                    width: parent.width
                    height: Math.ceil(metrics.lineSpacing)
                    color: Theme.tint(Theme.colors.accent, Theme.wash.hover)
                }
                Text {
                    x: Theme.space.s
                    y: Theme.space.xs
                    text: preview.item ? preview.item.preview : ""
                    font: metrics.font
                    color: Theme.colors.text
                }
            }
        }
    }
}

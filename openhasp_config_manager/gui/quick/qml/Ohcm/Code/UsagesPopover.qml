// The places a variable is used (`app.code.usages`, after a Ctrl+click on its key), to choose one: a card of the window
// at the click, with the places grouped by file (a row of each file above its places: the line and the code, the usage
// marked), and the lines around the current one beside the list, numbered and in the syntax colors. Up/Down move (over the
// rows of the files), Enter opens, Esc closes; a click opens one, a click on a file folds its places away (or shows them
// again), a press outside closes. The card is made the first time
// it shows, and kept.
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
    // the overlay of the text's window: an item made where no window is yet (a view opened again) gets it once the text has one
    readonly property Item stage: textItem ? textItem.Overlay.overlay : null
    property bool built: false

    parent: stage
    anchors.fill: parent
    z: 10
    visible: state.shown
    onVisibleChanged: if (visible) built = true

    readonly property point where: {
        void state.x; void state.y
        return textItem && stage && state.shown ? textItem.mapToItem(stage, state.x, state.y) : Qt.point(0, 0)
    }

    MouseArea {
        anchors.fill: parent
        onPressed: mouse => { root.code.closeUsages(); mouse.accepted = false }
    }

    FontMetrics { id: metrics; font.family: root.code.fontFamily; font.pointSize: root.code.fontSize * Theme.scale }

    Loader {
        active: root.built
        sourceComponent: Card {
            id: card
            objectName: "usagesPopover"
            readonly property int rowHeight: Math.ceil(metrics.height + Theme.space.s)
            width: Math.min(2 * Theme.size.menuTextWidth + 3 * padding, root.width - 2 * Theme.space.s)
            x: Math.round(Math.max(Theme.space.s, Math.min(root.where.x, root.width - width - Theme.space.s)))
            y: Math.round(root.where.y + metrics.height + height + Theme.space.xs <= root.height
                          ? root.where.y + metrics.height + Theme.space.xs : Math.max(Theme.space.s, root.where.y - height - Theme.space.xs))

            // the first row of a usage from `from` on in the direction (1 down, -1 up), or -1
            function usageRow(from, direction) {
                const items = root.state.items
                for (let row = from; row >= 0 && row < items.length; row += direction)
                    if (!items[row].header)
                        return row
                return -1
            }
            function step(direction) {
                const row = usageRow(list.currentIndex + direction, direction)
                if (row >= 0)
                    list.currentIndex = row
            }
            function focusList() {
                list.currentIndex = usageRow(0, 1)
                list.forceActiveFocus()
            }
            Component.onCompleted: focusList()
            Connections {
                target: root
                function onVisibleChanged() { if (root.visible) card.focusList() }
            }

            Label {
                text: root.state.title
                font.bold: true
            }
            RowLayout {
                width: card.width - 2 * card.padding
                spacing: Theme.space.s
                ListView {
                    id: list
                    objectName: "usagesList"
                    Layout.preferredWidth: Math.round((card.width - 2 * card.padding) / 2)
                    Layout.preferredHeight: Math.min(count, 12) * card.rowHeight
                    Layout.alignment: Qt.AlignTop
                    clip: true
                    model: root.state.items
                    highlightMoveDuration: 0
                    boundsBehavior: Flickable.StopAtBounds
                    keyNavigationEnabled: false
                    // a file folded or shown again: the current row is a usage still
                    onCountChanged: if (count > 0 && (currentIndex < 0 || currentIndex >= count || root.state.items[currentIndex].header))
                                        currentIndex = card.usageRow(0, 1)
                    ScrollBar.vertical: ScrollBar { }
                    Keys.onUpPressed: card.step(-1)
                    Keys.onDownPressed: card.step(1)
                    Keys.onReturnPressed: root.code.chooseUsage(root.state.items[currentIndex].index)
                    Keys.onEnterPressed: root.code.chooseUsage(root.state.items[currentIndex].index)
                    Keys.onEscapePressed: root.code.closeUsages()
                    delegate: Rectangle {
                        id: usage
                        required property var modelData
                        required property int index
                        readonly property bool header: modelData.header
                        objectName: header ? "usageFile_" + index : "usage_" + modelData.index
                        width: list.width
                        height: card.rowHeight
                        radius: Theme.radius.small
                        color: header ? "transparent"
                             : index === list.currentIndex ? Theme.colors.accent_tint
                             : usageMouse.containsMouse ? Theme.tint(Theme.colors.text, Theme.layer.hover) : "transparent"
                        Icon {
                            id: chevron
                            visible: usage.header
                            x: Theme.space.xs
                            anchors.verticalCenter: parent.verticalCenter
                            name: usage.header && usage.modelData.folded ? "chevron-right" : "chevron-down"
                            size: Theme.iconSize.small
                            color: Theme.colors.text_muted
                        }
                        Label {
                            visible: usage.header
                            x: chevron.x + chevron.width + Theme.space.xs
                            width: parent.width - x - Theme.space.xs
                            anchors.verticalCenter: parent.verticalCenter
                            text: usage.modelData.text
                            color: Theme.colors.text_muted
                            font.pointSize: Theme.fontSize.caption
                            font.bold: true
                            elide: Text.ElideMiddle
                        }
                        Text {
                            visible: !usage.header
                            x: Theme.space.m
                            width: parent.width - Theme.space.m - Theme.space.xs
                            anchors.verticalCenter: parent.verticalCenter
                            text: usage.modelData.code
                            textFormat: Text.RichText
                            font: metrics.font
                            color: Theme.colors.text
                            clip: true
                        }
                        MouseArea {
                            id: usageMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            onEntered: if (!usage.header) list.currentIndex = usage.index
                            onClicked: usage.header ? root.code.toggleUsagesFile(usage.index) : root.code.chooseUsage(usage.modelData.index)
                        }
                    }
                }
                Rectangle {
                    id: preview
                    objectName: "usagePreview"
                    readonly property var item: list.currentIndex >= 0 ? root.state.items[list.currentIndex] : undefined
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    color: Theme.colors.sunken
                    radius: Theme.radius.small
                    clip: true
                    Text {
                        objectName: "usagePreviewText"
                        y: Theme.space.xs
                        width: parent.width
                        leftPadding: Theme.space.s
                        // the lines start at `firstLine`: their numbers are part of the text
                        text: preview.item ? preview.item.preview : ""
                        textFormat: Text.RichText
                        font: metrics.font
                        color: Theme.colors.text
                    }
                }
            }
        }
    }
}

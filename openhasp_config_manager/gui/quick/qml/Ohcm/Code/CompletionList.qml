// The completion list of the text editor, below the cursor, with the explanation of the highlighted word beside it. An item
// of the window (in its overlay), not a popup window; the keys stay with the editor, which moves the highlight
// (`editor.completion.current`) and chooses with Enter or Tab. A click chooses too.
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

Item {
    id: root
    required property QtObject app
    required property QtObject editor
    required property Item textItem
    readonly property var state: editor.completion
    // the overlay of the text's window: an item made where no window is yet (a view opened again) gets it once the text has one
    readonly property Item stage: textItem ? textItem.Overlay.overlay : null

    parent: stage
    anchors.fill: parent
    z: 10
    visible: state.shown

    readonly property point where: {
        void state.x; void state.y
        return textItem && stage && state.shown ? textItem.mapToItem(stage, state.x, state.y + state.height) : Qt.point(0, 0)
    }

    FontMetrics { id: metrics; font: root.textItem.font }

    // made when it first shows, kept after: an editor whose list never shows builds none
    property bool built: false
    readonly property bool wanted: state.shown
    onWantedChanged: if (wanted) built = true
    Component.onCompleted: if (wanted) built = true

    Loader {
        anchors.fill: parent
        active: root.built
        sourceComponent: Item {
            Rectangle {
                id: list
                objectName: "completionList"
                readonly property int rowHeight: Math.ceil(metrics.height) + Theme.space.xs
                readonly property int widest: {
                    let width = 0
                    for (const word of root.state.words) width = Math.max(width, metrics.advanceWidth(word))
                    return Math.ceil(width)
                }
                width: Math.min(widest + 2 * Theme.space.s + Theme.size.scrollBarActive, Theme.size.actionMenuWidth)
                height: Math.min(root.state.words.length, 10) * rowHeight + 2 * Theme.space.xxs
                x: Math.round(Math.max(Theme.space.s, Math.min(root.where.x, root.width - width - Theme.space.s)))
                y: Math.round(root.where.y + height + Theme.space.xxs <= root.height ? root.where.y + Theme.space.xxs
                              : root.where.y - root.state.height - height - Theme.space.xxs)
                color: Theme.colors.raised
                border.color: Theme.colors.border
                radius: Theme.radius.small

                ListView {
                    id: words
                    objectName: "completionWords"
                    anchors { fill: parent; margins: Theme.space.xxs }
                    clip: true
                    model: root.state.words
                    currentIndex: root.state.current
                    boundsBehavior: Flickable.StopAtBounds
                    highlightMoveDuration: 0
                    ScrollBar.vertical: ScrollBar { }
                    delegate: Rectangle {
                        id: wordRow
                        required property string modelData
                        required property int index
                        objectName: "completion_" + modelData
                        width: words.width
                        height: list.rowHeight
                        radius: Theme.radius.small
                        color: index === root.state.current ? Theme.colors.accent_tint
                             : rowMouse.containsMouse ? Theme.tint(Theme.colors.text, Theme.layer.hover) : "transparent"
                        Text {
                            x: Theme.space.s
                            anchors.verticalCenter: parent.verticalCenter
                            text: wordRow.modelData
                            font: root.textItem.font
                            color: Theme.colors.text
                        }
                        MouseArea {
                            id: rowMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            onClicked: root.editor.chooseCompletion(wordRow.index)
                        }
                    }
                }
            }

            HelpCard {
                objectName: "completionHelp"
                help: root.state.help
                interactive: false
                monoFamily: root.textItem.font.family
                selectable: false
                readonly property bool fitsRight: list.x + list.width + Theme.space.xs + width <= root.width - Theme.space.s
                readonly property bool fitsLeft: list.x - Theme.space.xs - width >= Theme.space.s
                visible: root.state.help.shown && (fitsRight || fitsLeft)
                x: fitsRight ? list.x + list.width + Theme.space.xs : list.x - Theme.space.xs - width
                y: Math.round(Math.max(Theme.space.s, Math.min(list.y, root.height - height - Theme.space.s)))
            }
        }
    }
}

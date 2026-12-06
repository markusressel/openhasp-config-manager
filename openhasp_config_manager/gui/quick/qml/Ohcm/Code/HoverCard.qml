// The card of the hover of the text editor (`editor.hover`): the problems of a line and the explanation of the property or
// variable under the mouse. Above what it is about, below if there is no room above, never on it; an item of the
// window. The mouse can enter it (it stays then, so its text can be selected and its link followed).
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

Item {
    id: root
    required property QtObject editor
    required property Item textItem
    required property Item area
    readonly property var state: editor.hover
    // the overlay of the text's window: an item made where no window is yet (a view opened again) gets it once the text has one
    readonly property Item stage: textItem ? textItem.Overlay.overlay : null

    parent: stage
    anchors.fill: parent
    z: 10
    visible: state.shown

    readonly property point where: {
        void state.x; void state.y
        return textItem && stage && state.shown ? textItem.mapToItem(stage, state.x, state.y) : Qt.point(0, 0)
    }

    // made when it first shows, kept after: an editor whose list never shows builds none
    property bool built: false
    readonly property bool wanted: state.shown
    onWantedChanged: if (wanted) built = true
    Component.onCompleted: if (wanted) built = true

    Loader {
        anchors.fill: parent
        active: root.built
        sourceComponent: Item {
            HelpCard {
                id: card
                objectName: "hoverCard"
                help: root.state.help
                issues: root.state.issues
                monoFamily: root.textItem.font.family
                readonly property real above: root.where.y - Theme.space.xs
                readonly property bool fitsAbove: height + Theme.space.s <= above
                x: Math.round(Math.max(Theme.space.s, Math.min(root.where.x, root.width - width - Theme.space.s)))
                y: Math.round(fitsAbove ? above - height : root.where.y + root.state.height + Theme.space.xs)

                HoverHandler {
                    onHoveredChanged: hovered ? root.editor.cardEntered() : root.editor.cardLeft()
                }
            }
        }
    }
}

// A card on the window: raised, with a line around it; in the accent while it is the one picked, in the error color
// while it has a problem. Its children go into `content` (a column). It doesn't answer the mouse: a card that can be
// clicked shows a line under the mouse itself (e.g. a list of rows).
import QtQuick
import Ohcm

Rectangle {
    id: card
    property bool picked: false
    property bool problem: false
    default property alias content: column.data
    property alias spacing: column.spacing
    property int padding: Theme.space.m

    implicitWidth: Math.ceil(column.implicitWidth + 2 * padding)
    implicitHeight: column.implicitHeight + 2 * padding
    radius: Theme.radius.large
    color: Theme.colors.raised
    border.width: picked || problem ? Theme.focusWidth : Theme.borderWidth
    border.color: problem ? Theme.colors.error : picked ? Theme.colors.accent : Theme.colors.border
    Behavior on color { ColorFade {} }
    Behavior on border.color { ColorFade {} }

    Column {
        id: column
        x: card.padding
        y: card.padding
        width: card.width - 2 * card.padding
        spacing: Theme.space.s
    }
}

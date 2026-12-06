// A small bar that floats on the preview (the widget window's `floating_bar`): raised, with a line around it, its
// children in a row; `footer` (optional) goes centered below the row.
import QtQuick
import Ohcm
import Ohcm.Controls

Rectangle {
    id: bar
    default property alias content: row.data
    property alias footer: footerHolder.data

    implicitWidth: Math.ceil(Math.max(row.implicitWidth, footerHolder.childrenRect.width) + 2 * Theme.space.xs)
    implicitHeight: Math.ceil(row.implicitHeight + 2 * Theme.space.xs
                              + (footerHolder.children.length > 0 ? footerHolder.childrenRect.height + Theme.space.xs : 0))
    width: implicitWidth
    height: implicitHeight
    radius: Theme.radius.large
    color: Theme.colors.raised
    border.width: Theme.borderWidth
    border.color: Theme.colors.border
    Behavior on color { ColorFade {} }

    // the mouse on the bar is not over the plate below it (where Paste puts the objects)
    HoverHandler { blocking: true }
    // a press on the bar between its buttons doesn't reach the plate either
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }

    Row {
        id: row
        x: Theme.space.xs
        y: Theme.space.xs
        spacing: Theme.space.xxs
    }
    Item {
        id: footerHolder
        x: Math.round((bar.width - childrenRect.width) / 2)
        y: row.y + row.height
        width: childrenRect.width
        height: childrenRect.height
    }
}

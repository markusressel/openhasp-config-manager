// A hairline: 1 px thick and as wide as its parent, or as high with `vertical`. Anchor it to the edge it divides at.
import QtQuick
import Ohcm

Rectangle {
    property bool vertical: false
    implicitWidth: Theme.borderWidth
    implicitHeight: Theme.borderWidth
    width: vertical ? Theme.borderWidth : parent ? parent.width : Theme.borderWidth
    height: vertical ? parent ? parent.height : Theme.borderWidth : Theme.borderWidth
    color: Theme.colors.border
}

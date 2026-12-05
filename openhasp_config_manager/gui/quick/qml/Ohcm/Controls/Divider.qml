// A hairline: 1 px thick and as wide as its parent, or as high with `vertical`. Anchor it to the edge it divides at.
import QtQuick
import Ohcm

Rectangle {
    property bool vertical: false
    implicitWidth: 1
    implicitHeight: 1
    width: vertical ? 1 : parent ? parent.width : 1
    height: vertical ? parent ? parent.height : 1 : 1
    color: Theme.colors.border
}

// A small square of a color, e.g. a color of a plate object.
import QtQuick
import Ohcm

Rectangle {
    implicitWidth: Theme.dot.medium
    implicitHeight: Theme.dot.medium
    radius: Theme.radius.small / 2
    border.color: Theme.colors.control_border
    Behavior on color { ColorFade {} }
}

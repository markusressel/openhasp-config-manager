// A dot that marks a state or a node on a rail: filled in `hue` while `on`, a ring while not (in `offHue`, by default
// `hue`). A shape, not a character: a font puts a bullet wherever its glyph sits.
import QtQuick
import Ohcm

Rectangle {
    id: dot
    property bool on: true
    property color hue: Theme.colors.text
    property color offHue: hue
    property real size: Theme.dot.small
    property real ringWidth: 1.5
    implicitWidth: size
    implicitHeight: size
    width: size
    height: size
    radius: size / 2
    color: on ? hue : "transparent"
    border.width: on ? 0 : ringWidth
    border.color: on ? hue : offHue
    Behavior on color { ColorFade {} }
    Behavior on border.color { ColorFade {} }
}

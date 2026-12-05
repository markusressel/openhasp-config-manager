// The transition of what moves aside for a row that comes or goes: it glides along `axes` (`y`, or `x,y` in a flow).
// Use it as the `displaced` or `move` of a list.
import QtQuick
import Ohcm

Transition {
    property string axes: "y"

    ResizeAnimation { properties: axes }
}

// The handle between the center and a side, or between the two places of a side: a hairline in the middle of a strip
// that takes the accent under the mouse and while it is dragged. `ToolSide` counts on its thickness (`Theme.space.xs`).
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

Rectangle {
    id: handle
    // between items side by side: a line from top to bottom
    readonly property bool upright: height > width
    implicitWidth: Theme.space.xs
    implicitHeight: Theme.space.xs
    color: SplitHandle.pressed ? Theme.colors.accent
        : SplitHandle.hovered ? Theme.tint(Theme.colors.accent, Theme.wash.outline) : Theme.colors.surface
    Behavior on color { ColorFade {} }

    Divider {
        vertical: handle.upright
        x: handle.upright ? Math.floor(handle.width / 2) : 0
        y: handle.upright ? 0 : Math.floor(handle.height / 2)
    }
}

// A placeholder in the shape of what is coming: a title and rows of a name and a field, as quiet bars. It shows while a
// page or a form is built (`KeptLoader.placeholder`), so the layout does not jump when the content arrives. It takes the
// width of its parent; `rows` says how many rows of options it makes room for. A wave runs down the rows while it
// shows (each brightens and dims a little after the one above), so it is plain that something is on its way.
import QtQuick
import Ohcm

Column {
    id: skeleton
    objectName: "skeleton"
    property int rows: 6
    // whether the title bar comes first
    property bool titled: true
    // the width of the column of names
    property real nameWidth: 5 * Theme.controlHeight
    // where the wave is, 0 to 1, over `Theme.pulse`; it stands still without motion
    property real phase: 0
    readonly property bool waving: wave.running
    // how much later each row is than the one above, in parts of a wave
    readonly property real lag: 0.08
    // how bright row `at` is now, 0 to 1: its bars go from the wash of a hover to that of a press and back
    function level(at) {
        return waving ? 0.5 + 0.5 * Math.cos(2 * Math.PI * (phase - at * lag)) : 0
    }

    NumberAnimation on phase {
        id: wave
        from: 0
        to: 1
        duration: Math.max(1, Theme.pulse)
        loops: Animation.Infinite
        running: Theme.pulse > 0 && skeleton.visible
    }

    width: parent ? parent.width : 0
    spacing: Theme.space.m

    component Bar: Rectangle {
        property real level: 0
        color: Theme.tint(Theme.colors.text, Theme.layer.hover + (Theme.layer.press - Theme.layer.hover) * level)
        radius: Theme.radius.medium
    }

    Bar {
        visible: skeleton.titled
        level: skeleton.level(0)
        width: Math.round(Math.max(0, skeleton.width - 2 * skeleton.padding) * 0.3)
        height: Math.round(Theme.controlHeight * 0.6)
    }
    Repeater {
        model: skeleton.rows
        Row {
            id: row
            required property int index
            spacing: Theme.space.l
            readonly property real level: skeleton.level(index + 1)
            // the widths vary a little from row to row, as real fields do
            readonly property real share: 0.4 + 0.1 * ((index * 7) % 4)
            Bar {
                level: row.level
                width: Math.round(skeleton.nameWidth * (0.6 + 0.1 * ((row.index * 3) % 4)))
                height: Math.round(Theme.controlHeight * 0.5)
                anchors.verticalCenter: parent.verticalCenter
            }
            Bar {
                level: row.level
                width: Math.round(Math.max(0, skeleton.width - 2 * skeleton.padding - skeleton.nameWidth - row.spacing) * row.share)
                height: Theme.controlHeight
            }
        }
    }
}

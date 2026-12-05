// A side of the center (`name`: left, right, bottom): its two places (`ToolHost`), split. Its extent across (the width
// at the left and right, the height at the bottom) grows and shrinks when it opens and closes.
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

Item {
    id: toolSide
    required property Item area
    required property string name
    readonly property bool vertical: name !== "bottom"
    readonly property alias first: firstHost
    readonly property alias second: secondHost
    readonly property bool open: firstHost.shown !== "" || secondHost.shown !== ""
    // the host that keeps its view while the side shrinks: the one that closed last
    readonly property Item closingHost: !open && extent > 0 ? (firstHost.hiddenAt > secondHost.hiddenAt ? firstHost : secondHost) : null
    // the place whose size the side takes: the first that is open, as the widgets do
    readonly property QtObject sizePlace: firstHost.shown !== "" ? firstHost.place : secondHost.place
    // its size across while it is open
    readonly property int full: vertical ? sizePlace.width : sizePlace.height
    readonly property int wanted: open ? full : 0
    property bool animate: true
    property real extent: wanted
    Behavior on extent {
        enabled: toolSide.animate
        ResizeAnimation {}
    }
    // the split sets the preferred size itself when its handle is dragged: a binding wouldn't hold
    onExtentChanged: {
        const whole = Math.round(extent)
        SplitView.preferredWidth = whole
        SplitView.preferredHeight = whole
    }
    Component.onCompleted: extentChanged()
    objectName: "side_" + name
    visible: extent > 0
    SplitView.minimumWidth: vertical && open && extent >= wanted ? Theme.size.toolMinimum : 0
    SplitView.minimumHeight: !vertical && open && extent >= wanted ? Theme.size.toolMinimum : 0

    // the room of both places along the side, without the handle between them
    readonly property int along: (vertical ? height : width) - split.handleThickness
    // The first place's length along the side, while both show a view: in the ratio of their sizes once both have one
    // (as the widgets share the room), else what a compact view asks for (up to half), else half.
    readonly property int firstLength: {
        const first = firstHost.place, second = secondHost.place
        const half = Math.round(along / 2)
        if (first.hasSize && second.hasSize) {
            const a = vertical ? first.height : first.width, b = vertical ? second.height : second.width
            return Math.round(along * a / Math.max(1, a + b))
        }
        if (first.compact)
            return Math.min(firstHost.wantedLength, half)
        if (second.compact)
            return along - Math.min(secondHost.wantedLength, half)
        return half
    }
    onFirstLengthChanged: {
        firstHost.SplitView.preferredHeight = firstLength
        firstHost.SplitView.preferredWidth = firstLength
    }

    SplitView {
        id: split
        readonly property int handleThickness: firstHost.visible && secondHost.visible ? Theme.space.xs : 0
        anchors.fill: parent
        orientation: toolSide.vertical ? Qt.Vertical : Qt.Horizontal
        handle: ToolHandle {}
        onResizingChanged: if (!resizing) toolSide.area.keepSizes()

        ToolHost {
            id: firstHost
            area: toolSide.area
            side: toolSide
            slot: toolSide.vertical ? toolSide.name + "_top" : "bottom_left"
            SplitView.fillHeight: toolSide.vertical && secondHost.displayed === ""
            SplitView.fillWidth: !toolSide.vertical && secondHost.displayed === ""
            SplitView.minimumHeight: toolSide.vertical && secondHost.visible ? Theme.size.toolMinimum : 0
            SplitView.minimumWidth: !toolSide.vertical && secondHost.visible ? Theme.size.toolMinimum : 0
        }
        ToolHost {
            id: secondHost
            area: toolSide.area
            side: toolSide
            slot: toolSide.vertical ? toolSide.name + "_bottom" : "bottom_right"
            SplitView.fillHeight: toolSide.vertical
            SplitView.fillWidth: !toolSide.vertical
            SplitView.minimumHeight: toolSide.vertical && firstHost.visible ? Theme.size.toolMinimum : 0
            SplitView.minimumWidth: !toolSide.vertical && firstHost.visible ? Theme.size.toolMinimum : 0
        }
    }
}

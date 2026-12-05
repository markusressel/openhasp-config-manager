// A tooltip for the item it is in. A `group` (the item the tip is a part of, with an int property `tipsOver`) counts
// the tips of its parts that show, so the tip of the group waits while one of its parts shows its own. A tip that is
// destroyed while the mouse is on it gives its count back.
import QtQuick
import QtQuick.Controls
import Ohcm

Item {
    id: tip
    property string text
    property Item group: null
    property alias hovered: hover.hovered
    // whether this tip is in the count of its group now
    property bool counted: false
    anchors.fill: parent

    function count(on) {
        if (!group || on === counted)
            return
        group.tipsOver += on ? 1 : -1
        counted = on
    }

    HoverHandler {
        id: hover
        enabled: tip.text !== ""
        onHoveredChanged: tip.count(hovered)
    }
    Component.onDestruction: count(false)
    ToolTip.visible: hover.hovered && text !== ""
    ToolTip.text: text
}

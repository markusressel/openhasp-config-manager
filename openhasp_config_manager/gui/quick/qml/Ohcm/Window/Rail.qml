// A rail of tool window buttons at an edge of the window (`side`: left, right, bottom): the group of its first place at
// its start, that of the second at its end. It stays when it has no buttons, to take drops, and slides away while the
// rails are hidden (View > Tool window bars).
import QtQuick
import Ohcm
import Ohcm.Controls

Chrome {
    id: rail
    required property Item area
    required property string side
    readonly property bool vertical: side !== "bottom"
    readonly property real length: vertical ? height : width
    readonly property string firstSlot: vertical ? side + "_top" : "bottom_left"
    readonly property string secondSlot: vertical ? side + "_bottom" : "bottom_right"
    // its thickness, which slides to 0 while the rails are hidden; in whole pixels, as everything beside it moves along
    property real thickness: area.tools.showRails ? Theme.size.rail : 0
    Behavior on thickness { ResizeAnimation {} }

    objectName: "rail_" + side
    edge: side === "left" ? "right" : side === "right" ? "left" : "top"
    implicitWidth: vertical ? Math.round(thickness) : 0
    implicitHeight: vertical ? 0 : Math.round(thickness)
    visible: (vertical ? width : height) > 0
    clip: true

    // the middle of each button of a group, along the rail
    function centers(second) {
        const group = second ? secondGroup : firstGroup
        const out = []
        for (let i = 0; i < group.count; i++) {
            const item = group.itemAtIndex(i)
            const p = item.mapToItem(rail, item.width / 2, item.height / 2)
            out.push(vertical ? p.y : p.x)
        }
        return out
    }

    // where a button dropped at `index` of a place would go, along the rail
    function markAt(slot, index) {
        const group = slot === firstSlot ? firstGroup : secondGroup
        const start = vertical ? group.y : group.x
        if (group.count === 0)
            return slot === firstSlot ? start + Theme.space.xxs : start + (vertical ? group.height : group.width) - Theme.space.xxs
        if (index >= group.count) {
            const last = group.itemAtIndex(group.count - 1)
            return start + (vertical ? last.y + last.height : last.x + last.width) + Theme.space.xxs
        }
        const item = group.itemAtIndex(index)
        return start + (vertical ? item.y : item.x) - Theme.space.xxs
    }

    // The buttons of one place.
    component Group: ListView {
        id: group
        required property string slot
        objectName: "railGroup_" + slot
        model: rail.area.tools.places[slot].buttons
        interactive: false
        spacing: Theme.space.xxs
        orientation: rail.vertical ? ListView.Vertical : ListView.Horizontal
        width: rail.vertical ? Theme.size.rail : contentWidth
        height: rail.vertical ? contentHeight : Theme.size.rail
        delegate: RailButton { area: rail.area; side: rail.side; slot: group.slot }
    }

    Group {
        id: firstGroup
        slot: rail.firstSlot
        x: rail.vertical ? 0 : Theme.space.xxs
        y: rail.vertical ? Theme.space.xxs : 0
    }
    Group {
        id: secondGroup
        slot: rail.secondSlot
        x: rail.vertical ? 0 : rail.width - width - Theme.space.xxs
        y: rail.vertical ? rail.height - height - Theme.space.xxs : 0
    }

    // where the dragged button goes
    Rectangle {
        objectName: "dropMark_" + rail.side
        readonly property var target: rail.area.dropTarget
        readonly property bool here: target !== null && (target.slot === rail.firstSlot || target.slot === rail.secondSlot)
        readonly property int at: here ? Math.round(rail.markAt(target.slot, target.index)) : 0
        visible: here
        color: Theme.colors.accent
        x: rail.vertical ? Theme.space.xxs : at - Math.floor(Theme.focusWidth / 2)
        y: rail.vertical ? at - Math.floor(Theme.focusWidth / 2) : Theme.space.xxs
        width: rail.vertical ? rail.width - 2 * Theme.space.xxs : Theme.focusWidth
        height: rail.vertical ? Theme.focusWidth : rail.height - 2 * Theme.space.xxs
    }
}

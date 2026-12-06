// Buttons of which one is on, in one rounded frame: a thumb behind the one that is on slides to the next one picked.
// Its children are `SegmentButton`s; each says whether it is on (`checked`), so the page decides, not the click.
import QtQuick
import Ohcm

Rectangle {
    id: group
    default property alias buttons: row.data
    readonly property int inset: Theme.size.segmentInset
    // the button that is on, under the thumb
    readonly property Item current: {
        for (const child of row.children)
            if (child.checked && child.visible) return child
        return null
    }

    implicitWidth: row.implicitWidth + 2 * inset
    implicitHeight: Theme.controlHeight
    radius: Theme.radius.medium
    color: Theme.colors.raised
    border.width: Theme.borderWidth
    border.color: Theme.colors.control_border

    Rectangle {
        id: thumb
        objectName: "thumb"
        visible: group.current !== null
        x: group.current ? row.x + group.current.x : group.inset
        y: group.inset
        width: group.current ? group.current.width : 0
        height: group.height - 2 * group.inset
        radius: Theme.size.segmentRadius
        color: Theme.tint(Theme.colors.accent, Theme.wash.hover)
        Behavior on x { ResizeAnimation {} }
        Behavior on width { ResizeAnimation {} }
    }

    Row {
        id: row
        x: group.inset
        y: group.inset
        height: group.height - 2 * group.inset
        spacing: Theme.space.xxs
    }
}

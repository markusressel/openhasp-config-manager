// A place next to the center (`slot`): it shows the open view of its place (`shown`), or, while its side shrinks after
// it closed, the one it showed last. The views are moved into its `body` by `ToolWindowArea.arrange`.
import QtQuick
import Ohcm

Rectangle {
    id: host
    required property Item area
    required property Item side
    required property string slot
    readonly property QtObject place: area.tools.places[slot]
    readonly property string shown: place.shown
    property string lastShown: ""
    property int hiddenAt: 0
    readonly property string displayed: shown !== "" ? shown : side.closingHost === host ? lastShown : ""
    readonly property alias body: content
    // the length along its side that its view asks for (a compact view takes no more)
    readonly property int wantedLength: {
        const view = displayed !== "" ? area.viewItems[displayed] : null
        return view ? (side.vertical ? view.wantedHeight : view.wantedWidth) : 0
    }

    objectName: "host_" + slot
    color: Theme.colors.surface
    clip: true
    visible: displayed !== ""
    onShownChanged: {
        if (shown !== "")
            lastShown = shown
        else
            hiddenAt = ++area.serial
    }
    Component.onCompleted: if (shown !== "") lastShown = shown
    onDisplayedChanged: Qt.callLater(area.arrange)

    // While its side grows or shrinks, the view keeps its whole size and slides (clipped) instead of laying out its
    // content again in every frame; it sticks to the edge next to the center.
    Item {
        id: content
        objectName: "hostBody_" + host.slot
        readonly property bool sliding: host.side.extent !== host.side.wanted
        width: host.side.vertical && sliding ? Math.max(host.width, host.side.full) : host.width
        height: !host.side.vertical && sliding ? Math.max(host.height, host.side.full) : host.height
        x: host.side.name === "left" ? host.width - width : 0
    }
    // the place the dragged button goes to, while its view is open
    Rectangle {
        objectName: "dropPlace_" + host.slot
        anchors { fill: parent; margins: Theme.space.xs }
        z: 1
        visible: host.area.dropTarget !== null && host.area.dropTarget.slot === host.slot && host.area.dragName !== ""
                 && host.area.viewItems[host.area.dragName].row.open && host.shown !== ""
        color: Theme.tint(Theme.colors.accent, Theme.wash.hover)
        border.width: Theme.focusWidth
        border.color: Theme.colors.accent
        radius: Theme.radius.medium
    }
}

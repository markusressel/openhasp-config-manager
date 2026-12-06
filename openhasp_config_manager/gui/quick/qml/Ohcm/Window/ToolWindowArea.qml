// The tool windows around the center, like those of IntelliJ (window/tool_windows.py has the arrangement and does what
// the user does to it; this only shows and moves). The center goes in as the content of this item.
//
// A rail of buttons at the left, right and bottom edge (`Rail`), each with two groups: a place (`Slot`) each. Around the
// center a split: the left side, the middle (the center over the bottom side) and the right side. A side (`ToolSide`)
// is a split of its two places (`ToolHost`); a host shows the open view of its place.
//
// The views (`ToolView`) are made once, in `parking`, and moved into the host of their place while they are open (a
// split doesn't follow items that are reparented in and out, so the hosts stay in the splits and the views move between
// them). Their content is built when they first open. A side grows and shrinks when it opens and closes; the host that
// closed last keeps its view while its side shrinks.
//
// A button is dragged to another group or rail (a picture of it follows the mouse, the rail marks where it goes), or
// moved with its context menu (*Move to*). The sizes go back to the backend when a handle is let go.
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

Item {
    id: root
    required property QtObject app
    readonly property QtObject tools: app.toolWindows
    default property alias center: centerSlot.data

    objectName: "toolWindowArea"

    // The smallest size that fits the rails, the center and the open sides at their minimum (the window's minimum, as
    // the widget window has it): in a smaller window the sides would cover the rails.
    readonly property int minimumWidth: {
        const handle = Theme.space.xs, side = Theme.size.toolMinimum + handle
        const middle = Math.max(Theme.size.centerMinimum, bottomSide.open ? 2 * Theme.size.toolMinimum + handle : 0)
        return leftRail.width + rightRail.width + middle + (leftSide.open ? side : 0) + (rightSide.open ? side : 0)
    }
    readonly property int minimumHeight: {
        const handle = Theme.space.xs, both = 2 * Theme.size.toolMinimum + handle
        const middle = Theme.size.centerMinimum + (bottomSide.open ? Theme.size.toolMinimum + handle : 0)
        return bottomRail.height + Math.max(middle, leftSide.open ? both : 0, rightSide.open ? both : 0)
    }

    // --- the views and where they are ---

    // the view of each name (filled by the views themselves)
    property var viewItems: ({})
    // counts hides, so a side that closes knows which of its hosts closed last
    property int serial: 0
    readonly property var hosts: ({
        left_top: leftSide.first, left_bottom: leftSide.second,
        right_top: rightSide.first, right_bottom: rightSide.second,
        bottom_left: bottomSide.first, bottom_right: bottomSide.second
    })

    function registerView(name, item) {
        // a new map, so the bindings that read it before the view was there hear of it
        viewItems = Object.assign({}, viewItems, {[name]: item})
        Qt.callLater(arrange)
    }

    // Puts every view where it is now: into the host that shows it, else into parking.
    function arrange() {
        const targets = {}
        for (const slot in hosts) {
            const host = hosts[slot]
            if (host.displayed !== "" && (targets[host.displayed] === undefined || host.shown !== ""))
                targets[host.displayed] = host.body
        }
        for (const name in viewItems) {
            const target = targets[name] ?? parking
            if (viewItems[name].parent !== target)
                viewItems[name].parent = target
        }
    }

    // What the user dragged the handles to is kept when they let go. Across a side its own size, along it the host's:
    // a split lays out its children only at the next polish, so a host doesn't have the new size of its side yet.
    function keepSizes() {
        const sizes = {}
        for (const slot in hosts) {
            const host = hosts[slot], side = host.side
            if (host.shown !== "" && host.visible)
                sizes[slot] = side.vertical ? [side.width, host.height] : [host.width, side.height]
        }
        for (const side of [leftSide, rightSide, bottomSide]) side.animate = false
        tools.setSizes(sizes)
        for (const side of [leftSide, rightSide, bottomSide]) side.animate = true
    }

    // --- dragging a button ---

    // the view whose button is dragged, "" for none
    property string dragName: ""
    // where the dragged button would go: {slot, index}, or null away from the rails
    property var dropTarget: null

    function dragStarted(button, at) {
        const grip = button.mapFromItem(null, at)
        ghost.grip = Qt.point(Math.round(grip.x), Math.round(grip.y))
        ghost.at = root.mapFromItem(null, at)
        ghost.source = ""
        button.grabToImage(result => ghost.source = result.url)
        dragName = button.name
        dropTarget = null
    }

    // How far into the window a rail takes drops, beyond itself.
    readonly property int catchZone: 3 * Theme.size.rail

    // The place and index a button dropped at `at` (a point of the window) goes to, null away from the rails: on a rail
    // first, else near one (its catch zone; at the corners the bottom rail and a side rail share it).
    function targetAt(at) {
        for (const zone of [0, catchZone]) {
            for (const rail of [leftRail, rightRail, bottomRail]) {
                if (!rail.visible)
                    continue
                const p = rail.mapFromItem(null, at)
                const inside = rail.vertical
                    ? p.y >= 0 && p.y <= rail.height
                      && (rail.side === "left" ? p.x >= 0 && p.x <= rail.width + zone : p.x >= -zone && p.x <= rail.width)
                    : p.x >= 0 && p.x <= rail.width && p.y >= -zone && p.y <= rail.height
                if (inside)
                    return tools.dropTarget(rail.side, rail.length, rail.vertical ? p.y : p.x,
                                            rail.centers(false), rail.centers(true))
            }
        }
        return null
    }

    function dragMoved(at) {
        ghost.at = root.mapFromItem(null, at)
        dropTarget = targetAt(at)
    }

    function dropped(at) {
        const target = targetAt(at)
        const name = dragName
        dragName = ""
        dropTarget = null
        ghost.source = ""
        if (target !== null)
            tools.move(name, target.slot, target.index)
    }

    // --- the context menu of a view: open or close it, move it ---

    function openMenu(name, button, x, y) {
        viewMenu.name = name
        viewMenu.popup(button, Math.round(x), Math.round(y))
    }

    // --- the area ---

    Item { id: parking; objectName: "toolParking"; visible: false }
    Repeater {
        parent: parking
        model: root.tools.views
        delegate: ToolView { area: root }
    }

    // Tab goes through the window in the order of these items: the left rail, the left views, the center, the views
    // below it, the right views, the right rail, the bottom rail
    Rail { id: leftRail; area: root; side: "left"; anchors { left: parent.left; top: parent.top; bottom: parent.bottom } }

    SplitView {
        objectName: "toolSplit"
        anchors { left: leftRail.right; right: rightRail.left; top: parent.top; bottom: bottomRail.top }
        orientation: Qt.Horizontal
        handle: ToolHandle {}
        onResizingChanged: if (!resizing) root.keepSizes()

        ToolSide { id: leftSide; area: root; name: "left" }
        SplitView {
            objectName: "toolMiddle"
            SplitView.fillWidth: true
            SplitView.minimumWidth: Theme.size.centerMinimum
            orientation: Qt.Vertical
            handle: ToolHandle {}
            onResizingChanged: if (!resizing) root.keepSizes()

            Item {
                id: centerSlot
                objectName: "toolCenter"
                SplitView.fillHeight: true
                SplitView.minimumHeight: Theme.size.centerMinimum
                clip: true
            }
            ToolSide { id: bottomSide; area: root; name: "bottom" }
        }
        ToolSide { id: rightSide; area: root; name: "right" }
    }

    Rail { id: rightRail; area: root; side: "right"; anchors { right: parent.right; top: parent.top; bottom: parent.bottom } }
    Rail {
        id: bottomRail
        area: root
        side: "bottom"
        anchors { left: leftRail.right; right: rightRail.left; bottom: parent.bottom }
    }

    Menu {
        id: viewMenu
        objectName: "toolWindowMenu"
        property string name: ""
        readonly property var row: name !== "" ? root.viewItems[name].row : ({title: "", open: false, slot: ""})

        MenuItem {
            objectName: "toolMenuToggle"
            text: viewMenu.row.open ? "Close" : "Open"
            onTriggered: root.tools.toggle(viewMenu.name)
        }
        Menu {
            id: moveMenu
            objectName: "toolMenuMove"
            title: "Move to"
            Instantiator {
                model: root.tools.slots
                delegate: MenuItem {
                    required property var modelData
                    objectName: "moveTo_" + modelData.slot
                    text: modelData.label
                    checkable: true
                    checked: viewMenu.row.slot === modelData.slot
                    // not `!checked`: a click checks the item before it triggers, which would turn it off first
                    enabled: viewMenu.row.slot !== modelData.slot
                    // a triggered checkable item checks itself: the binding comes back from the backend
                    onTriggered: {
                        checked = Qt.binding(() => viewMenu.row.slot === modelData.slot)
                        root.tools.move(viewMenu.name, modelData.slot, -1)
                    }
                }
                onObjectAdded: (index, object) => moveMenu.insertItem(index, object)
                onObjectRemoved: (index, object) => moveMenu.removeItem(object)
            }
        }
    }

    // a picture of the dragged button under the mouse, held where it was grabbed
    Image {
        id: ghost
        objectName: "toolDragGhost"
        property point at
        property point grip
        z: 10
        visible: root.dragName !== "" && source != ""
        x: Math.round(at.x - grip.x)
        y: Math.round(at.y - grip.y)
        opacity: 0.85
    }
}

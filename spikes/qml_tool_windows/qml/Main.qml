// Spike 3: IntelliJ-like tool windows in Qt Quick. `rails` (backend.py) wraps `ToolWindowLayout`; this file only shows
// and moves.
//
// The window: a rail of buttons at the left, right and bottom edge, each with two groups (a place, `Slot`, each). Around
// the center (the preview) a split: the left side, the middle (the center over the bottom side) and the right side. A
// side (`Side`) is a split of its two places (`Host`); a host shows the open view of its place.
//
// The views are panels (`Panel`), built once in `parking` and moved into the host of their place while they are open
// (as in xtouch-daemon's PanelArea: a split doesn't follow items that are reparented in and out, so the hosts stay in the
// splits and the panels move between them). A side grows and shrinks (`extent`) when it opens and closes; the host that
// closed last keeps its panel while its side shrinks.
//
// A button is dragged to another group or rail (a picture of it follows the mouse, the rail shows where it goes), or
// moved with its context menu (Move to). Sizes go back to the backend when a handle is let go.
import QtQuick
import QtQuick.Controls

ApplicationWindow {
    id: window
    required property QtObject rails
    readonly property var st: rails.state

    width: 1200
    height: 800
    visible: true
    color: Theme.colors.window
    title: "Spike 3: tool windows"

    // --- the panels and where they are ---

    // the panel of each view, by name (filled by the panels themselves)
    property var panelItems: ({})
    property int panelsBuilt: 0
    // counts hides, so a side that closes knows which of its hosts closed last
    property int serial: 0
    readonly property var hosts: ({
        left_top: leftSide.first, left_bottom: leftSide.second,
        right_top: rightSide.first, right_bottom: rightSide.second,
        bottom_left: bottomSide.first, bottom_right: bottomSide.second
    })

    // Puts every panel where it is now: into the host that shows it, else into parking.
    function arrange() {
        const targets = {}
        for (const slot in hosts) {
            const host = hosts[slot]
            if (host.displayed !== "" && (targets[host.displayed] === undefined || host.shown !== ""))
                targets[host.displayed] = host.body
        }
        for (const name in panelItems) {
            const target = targets[name] ?? parking
            if (panelItems[name].parent !== target)
                panelItems[name].parent = target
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
        rails.setSizes(sizes)
        for (const side of [leftSide, rightSide, bottomSide]) side.animate = true
    }

    // --- dragging a button ---

    property string dragName: ""
    // where the dragged button would go: {slot, index}, or null away from the rails
    property var dropTarget: null

    function dragStarted(button, at) {
        const grip = button.mapFromItem(null, at)
        ghost.grip = grip
        ghost.at = at
        ghost.width = button.width
        ghost.height = button.height
        ghost.source = ""
        button.grabToImage(result => ghost.source = result.url)
        dragName = button.name
        dropTarget = null
    }

    // How far into the window a rail takes drops, beyond itself.
    readonly property real catchZone: 3 * Theme.size.rail

    // The place and index a button dropped at `at` (a point of the window) goes to, null away from the rails: on a rail
    // first, else near one (its catch zone; at the corners the bottom rail and a side rail share it).
    function targetAt(at) {
        const all = [leftRail, rightRail, bottomRail]
        for (const zone of [0, catchZone]) {
            for (const rail of all) {
                const p = rail.mapFromItem(null, at)
                const inside = rail.vertical
                    ? p.y >= 0 && p.y <= rail.height
                      && (rail.side === "left" ? p.x >= 0 && p.x <= rail.width + zone : p.x >= -zone && p.x <= rail.width)
                    : p.x >= 0 && p.x <= rail.width && p.y >= -zone && p.y <= rail.height
                if (inside)
                    return rails.dropTarget(rail.side, rail.length, rail.vertical ? p.y : p.x,
                                            rail.centers(false), rail.centers(true))
            }
        }
        return null
    }

    function dragMoved(at) {
        ghost.at = at
        dropTarget = targetAt(at)
    }

    function dropped(at) {
        const target = targetAt(at)
        const name = dragName
        dragName = ""
        dropTarget = null
        ghost.source = ""
        if (target !== null)
            rails.move(name, target.slot, target.index)
    }

    function openMenu(button) {
        viewMenu.name = button.name
        viewMenu.popup(button, button.width / 2, button.height / 2)
    }

    // --- components ---

    // A button of a rail: a click opens or closes its view, a drag moves it, the context menu has Move to. Checked is the
    // view's state in the backend, the button keeps none.
    component RailButton: AbstractButton {
        id: button
        required property string modelData
        required property bool vertical
        required property string side
        readonly property string name: modelData
        objectName: "railButton_" + name
        checked: window.st.open[name] === true
        focusPolicy: Qt.StrongFocus
        hoverEnabled: true
        implicitWidth: vertical ? Theme.size.rail : label.implicitWidth + 2 * Theme.space.s
        implicitHeight: vertical ? label.implicitWidth + 2 * Theme.space.s : Theme.size.rail
        opacity: window.dragName === name ? 0.35 : 1
        onClicked: window.rails.toggle(name)
        Keys.onMenuPressed: window.openMenu(button)
        Keys.onPressed: event => {
            if (event.key === Qt.Key_F10 && (event.modifiers & Qt.ShiftModifier)) {
                window.openMenu(button)
                event.accepted = true
            }
        }

        background: Rectangle {
            radius: Theme.radius
            color: button.checked ? Theme.colors.checked : button.hovered ? Theme.colors.hover : "transparent"
            border.width: button.visualFocus ? 1 : 0
            border.color: Theme.colors.accent
            Behavior on color { ColorAnimation { duration: Theme.fade } }
        }
        contentItem: Item {
            Text {
                id: label
                anchors.centerIn: parent
                rotation: button.side === "left" ? -90 : button.side === "right" ? 90 : 0
                text: window.st.titles[button.name]
                font.pointSize: Theme.fontSize
                color: button.checked ? Theme.colors.text : Theme.colors.text_muted
            }
        }

        DragHandler {
            id: drag
            target: null
            onActiveChanged: active ? window.dragStarted(button, centroid.scenePressPosition) : window.dropped(centroid.scenePosition)
            onCentroidChanged: if (active) window.dragMoved(centroid.scenePosition)
        }
        TapHandler {
            acceptedButtons: Qt.RightButton
            onTapped: window.openMenu(button)
        }
    }

    // The buttons of one place: a group of a rail.
    component RailGroup: ListView {
        id: group
        required property string slot
        required property bool vertical
        required property string side
        // the names of its views; set only when they change, so the buttons stay (and keep the focus) on other changes
        readonly property var current: window.st.slots[slot]
        property var names: []
        onCurrentChanged: if (JSON.stringify(current) !== JSON.stringify(names)) names = current
        Component.onCompleted: names = current

        objectName: "railGroup_" + slot
        model: names
        interactive: false
        spacing: Theme.space.xs
        orientation: vertical ? ListView.Vertical : ListView.Horizontal
        width: vertical ? Theme.size.rail : contentWidth
        height: vertical ? contentHeight : Theme.size.rail
        delegate: RailButton { vertical: group.vertical; side: group.side }
    }

    // A rail: the group of the first place at its start, that of the second at its end. It stays when it has no buttons,
    // to take drops.
    component Rail: Rectangle {
        id: rail
        required property string side
        readonly property bool vertical: side !== "bottom"
        readonly property real length: vertical ? height : width
        readonly property string firstSlot: vertical ? side + "_top" : "bottom_left"
        readonly property string secondSlot: vertical ? side + "_bottom" : "bottom_right"
        objectName: "rail_" + side
        color: Theme.colors.chrome
        implicitWidth: Theme.size.rail
        implicitHeight: Theme.size.rail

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
                return slot === firstSlot ? start : start + (vertical ? group.height : group.width)
            if (index >= group.count) {
                const last = group.itemAtIndex(group.count - 1)
                return start + (vertical ? last.y + last.height : last.x + last.width) + Theme.space.xxs
            }
            const item = group.itemAtIndex(index)
            return start + (vertical ? item.y : item.x) - Theme.space.xxs
        }

        RailGroup {
            id: firstGroup
            slot: rail.firstSlot
            vertical: rail.vertical
            side: rail.side
            x: 0
            y: 0
        }
        RailGroup {
            id: secondGroup
            slot: rail.secondSlot
            vertical: rail.vertical
            side: rail.side
            x: rail.vertical ? 0 : rail.width - width
            y: rail.vertical ? rail.height - height : 0
        }

        // where the dragged button goes
        Rectangle {
            objectName: "dropMark_" + rail.side
            readonly property var target: window.dropTarget
            readonly property bool here: target !== null && (target.slot === rail.firstSlot || target.slot === rail.secondSlot)
            visible: here
            color: Theme.colors.accent
            readonly property real at: here ? rail.markAt(target.slot, target.index) : 0
            x: rail.vertical ? Theme.space.xxs : at - 1
            y: rail.vertical ? at - 1 : Theme.space.xxs
            width: rail.vertical ? rail.width - 2 * Theme.space.xxs : 2
            height: rail.vertical ? 2 : rail.height - 2 * Theme.space.xxs
        }
    }

    // A place next to the center: it shows the open view of its place (`shown`), or, while its side shrinks after it
    // closed, the one it showed last.
    component Host: Rectangle {
        id: host
        required property string slot
        required property Item side
        readonly property string shown: window.st.shown[slot]
        property string lastShown: ""
        property int hiddenAt: 0
        readonly property string displayed: shown !== "" ? shown : side.closingHost === host ? lastShown : ""
        readonly property alias body: content
        objectName: "host_" + slot
        color: Theme.colors.panel
        clip: true
        visible: displayed !== ""
        onShownChanged: {
            if (shown !== "")
                lastShown = shown
            else
                hiddenAt = ++window.serial
        }
        Component.onCompleted: if (shown !== "") lastShown = shown
        onDisplayedChanged: Qt.callLater(window.arrange)

        // While its side grows or shrinks, the panel keeps its whole size and slides (clipped) instead of laying out
        // its content again in every frame; it sticks to the edge next to the center.
        Item {
            id: content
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
            visible: window.dropTarget !== null && window.dropTarget.slot === host.slot && window.dragName !== ""
                     && window.st.open[window.dragName] === true && host.shown !== ""
            color: Qt.rgba(0.21, 0.45, 0.94, 0.15)
            border.width: 2
            border.color: Theme.colors.accent
            radius: Theme.radius
        }
    }

    component Handle: Rectangle {
        implicitWidth: Theme.size.handle
        implicitHeight: Theme.size.handle
        color: SplitHandle.pressed ? Theme.colors.accent : SplitHandle.hovered ? Theme.colors.text_muted : Theme.colors.border
    }

    // A side of the center: its two places, split. Its extent across (the width at the left and right, the height at
    // the bottom) grows and shrinks when it opens and closes.
    component Side: Item {
        id: side
        required property string name
        readonly property bool vertical: name !== "bottom"
        readonly property alias first: firstHost
        readonly property alias second: secondHost
        readonly property bool open: firstHost.shown !== "" || secondHost.shown !== ""
        // the host that keeps its view while the side shrinks: the one that closed last
        readonly property Item closingHost: !open && extent > 0 ? (firstHost.hiddenAt > secondHost.hiddenAt ? firstHost : secondHost) : null
        // the place whose size the side takes: the first that is open, as the widgets do
        readonly property string sizeSlot: firstHost.shown !== "" ? firstHost.slot : secondHost.slot
        // its size across while it is open
        readonly property real full: window.st.sizes[sizeSlot][vertical ? 0 : 1]
        readonly property real wanted: open ? full : 0
        property bool animate: true
        property real extent: wanted
        Behavior on extent {
            enabled: side.animate
            NumberAnimation { duration: Theme.resize; easing.type: Easing.OutCubic }
        }
        // the split sets the preferred size itself when its handle is dragged: a binding wouldn't hold
        onExtentChanged: {
            SplitView.preferredWidth = extent
            SplitView.preferredHeight = extent
        }
        Component.onCompleted: extentChanged()
        objectName: "side_" + name
        visible: extent > 0
        SplitView.minimumWidth: vertical && open && extent >= wanted ? Theme.size.placeMinimum : 0
        SplitView.minimumHeight: !vertical && open && extent >= wanted ? Theme.size.placeMinimum : 0

        // the first place's length along the side, while both show a view: as remembered, else half
        readonly property real firstLength: {
            const along = vertical ? 1 : 0
            if (window.st.sized[firstHost.slot] && window.st.sized[secondHost.slot])
                return window.st.sizes[firstHost.slot][along]
            return ((vertical ? height : width) - Theme.size.handle) / 2
        }
        onFirstLengthChanged: {
            firstHost.SplitView.preferredHeight = firstLength
            firstHost.SplitView.preferredWidth = firstLength
        }

        SplitView {
            anchors.fill: parent
            orientation: side.vertical ? Qt.Vertical : Qt.Horizontal
            handle: Handle {}
            onResizingChanged: if (!resizing) window.keepSizes()

            Host {
                id: firstHost
                slot: side.vertical ? side.name + "_top" : "bottom_left"
                side: side
                SplitView.fillHeight: side.vertical && secondHost.displayed === ""
                SplitView.fillWidth: !side.vertical && secondHost.displayed === ""
                SplitView.minimumHeight: side.vertical && secondHost.visible ? Theme.size.placeMinimum : 0
                SplitView.minimumWidth: !side.vertical && secondHost.visible ? Theme.size.placeMinimum : 0
            }
            Host {
                id: secondHost
                slot: side.vertical ? side.name + "_bottom" : "bottom_right"
                side: side
                SplitView.fillHeight: side.vertical
                SplitView.fillWidth: !side.vertical
                SplitView.minimumHeight: side.vertical && firstHost.visible ? Theme.size.placeMinimum : 0
                SplitView.minimumWidth: !side.vertical && firstHost.visible ? Theme.size.placeMinimum : 0
            }
        }
    }

    // A view: built once, with state that has to survive a move (a counter and a text field).
    component Panel: Rectangle {
        id: panel
        required property string modelData
        readonly property string name: modelData
        property int count: 0
        objectName: "panel_" + name
        anchors.fill: parent
        color: Theme.colors.panel
        Component.onCompleted: {
            window.panelItems[name] = panel
            window.panelsBuilt += 1
        }

        Rectangle {
            id: header
            width: parent.width
            height: Theme.size.header
            color: Theme.colors.chrome
            Label {
                anchors { left: parent.left; leftMargin: Theme.space.s; verticalCenter: parent.verticalCenter }
                text: window.st.titles[panel.name]
                font.bold: true
                color: Theme.colors.text_muted
            }
            ToolButton {
                objectName: "hide_" + panel.name
                anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                height: parent.height
                text: "–"
                onClicked: window.rails.setOpen(panel.name, false)
            }
        }
        Column {
            anchors { top: header.bottom; left: parent.left; right: parent.right; margins: Theme.space.s }
            spacing: Theme.space.s
            Button {
                objectName: "counter_" + panel.name
                text: "Clicked " + panel.count + " times"
                onClicked: panel.count += 1
            }
            TextField {
                objectName: "field_" + panel.name
                width: Math.min(parent.width, 220)
                placeholderText: "Type something"
            }
            Label {
                text: "In " + window.st.labels[window.st.slotOf[panel.name]]
                color: Theme.colors.text_muted
            }
        }
    }

    component MoveItem: MenuItem {
        required property string slot
        objectName: "moveTo_" + slot
        text: window.st.labels[slot]
        enabled: window.st.slotOf[viewMenu.name] !== slot
        onTriggered: window.rails.move(viewMenu.name, slot, -1)
    }

    // --- the window ---

    Item { id: parking; objectName: "parking"; visible: false }
    Repeater {
        parent: parking
        // set once: a new model would build the panels again
        Component.onCompleted: model = window.rails.state.names
        delegate: Panel {}
    }

    Rail { id: leftRail; side: "left"; anchors { left: parent.left; top: parent.top; bottom: parent.bottom } }
    Rail { id: rightRail; side: "right"; anchors { right: parent.right; top: parent.top; bottom: parent.bottom } }
    Rail { id: bottomRail; side: "bottom"; anchors { left: leftRail.right; right: rightRail.left; bottom: parent.bottom } }

    SplitView {
        objectName: "area"
        anchors { left: leftRail.right; right: rightRail.left; top: parent.top; bottom: bottomRail.top }
        orientation: Qt.Horizontal
        handle: Handle {}
        onResizingChanged: if (!resizing) window.keepSizes()

        Side { id: leftSide; name: "left" }
        SplitView {
            objectName: "middle"
            SplitView.fillWidth: true
            SplitView.minimumWidth: Theme.size.centerMinimum
            orientation: Qt.Vertical
            handle: Handle {}
            onResizingChanged: if (!resizing) window.keepSizes()

            Rectangle {
                objectName: "center"
                SplitView.fillHeight: true
                SplitView.minimumHeight: Theme.size.centerMinimum
                color: Theme.colors.center
                Label {
                    anchors.centerIn: parent
                    text: "Preview (the center)"
                    color: Theme.colors.text_muted
                }
            }
            Side { id: bottomSide; name: "bottom" }
        }
        Side { id: rightSide; name: "right" }
    }

    Menu {
        id: viewMenu
        objectName: "viewMenu"
        popupType: Popup.Item
        property string name: ""
        MenuItem {
            objectName: "menuToggle"
            text: (window.st.open[viewMenu.name] ? "Hide " : "Show ") + (window.st.titles[viewMenu.name] ?? "")
            onTriggered: window.rails.toggle(viewMenu.name)
        }
        Menu {
            objectName: "moveMenu"
            title: "Move to"
            popupType: Popup.Item
            MoveItem { slot: "left_top" }
            MoveItem { slot: "left_bottom" }
            MoveItem { slot: "right_top" }
            MoveItem { slot: "right_bottom" }
            MoveItem { slot: "bottom_left" }
            MoveItem { slot: "bottom_right" }
        }
    }

    // a picture of the dragged button under the mouse, held where it was grabbed
    Image {
        id: ghost
        objectName: "dragGhost"
        property point at
        property point grip
        z: 10
        visible: window.dragName !== "" && source != ""
        x: at.x - grip.x
        y: at.y - grip.y
        opacity: 0.85
    }
}

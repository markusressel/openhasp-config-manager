// A Loader for something made once and kept while another one shows (a page, a form). While it shows it has the width
// (and with `fillHeight` the height) of `area`; hidden it keeps the size it had and leaves the tree of items of the
// window (Qt goes through all items of a window, hidden ones too, at every change of its size: the forms made so far
// made a resize slow). One that shows again comes back and takes the size of the area once.
//
// With `lazy` it is made when `shown` first becomes true, and kept after. Showing and hiding it (the opacity and
// `visible`) is up to the one that uses it.
//
// It is built over several frames (`asynchronous`), so the window keeps drawing and takes input while a big page
// builds. Whoever needs the item waits for `ready` (or `loaded`), never for a time. While it builds, the `placeholder`
// shows (a `Skeleton`): only when the build takes longer than `Theme.placeholderDelay`, so a fast build shows no
// placeholder; the placeholder then fades out and the content fades in.
//
// Instead of a `sourceComponent` it takes a QML file (`source`) with the `properties` its root gets as it is made: a
// component made elsewhere can't get its required properties through a Loader. A `source` takes the place of the
// `sourceComponent`, also one that comes later: then what was made of the `sourceComponent` goes (keep the
// `sourceComponent` as it is: a Loader that gets a new one forgets its `source`).
//
// The Loader is inside, beside the placeholder, and stays invisible until the content is made: a Loader puts what it
// builds into the window while it builds it (before its `item` is set), so a page would show half of itself.
import QtQuick
import Ohcm

Item {
    id: kept
    property alias sourceComponent: loader.sourceComponent
    // a QML file to make instead of `sourceComponent`, and the initial properties of its root
    property url source
    property var properties: ({})
    property alias asynchronous: loader.asynchronous
    readonly property alias item: loader.item
    readonly property alias status: loader.status
    signal loaded()
    // the item whose size it takes while it shows: its siblings share it, so it is never the parent by default
    required property Item area
    property bool fillHeight: true
    // whether it is the one that shows now, and whether it is made only once it was
    property bool shown: true
    property bool lazy: false
    property bool visited: false
    // what shows while the content builds; none: nothing
    property Component placeholder: null
    // the content is made, with all its parts: the Loader is `Ready` when its own item is, but the parts that are
    // built over several frames too go on after that (`Building.busy`), so shown then it would show half of itself.
    // Once made it stays made, also while something else is built.
    property bool ready: false
    readonly property bool made: status === Loader.Ready && !Building.busy
    // whether `contentHeight` is known: the content is made, or the placeholder shows. Before, a container that takes
    // the height keeps the one it has (it would be cut to nothing while a fast build runs)
    readonly property bool sized: ready || slow
    // the height of what shows now: the content, or the placeholder while there is none
    readonly property real contentHeight: ready && item ? item.height : veilContent.item ? veilContent.item.height : 0
    // the size it had when it was hidden: it keeps it, so showing it again does not make the area re-lay it out
    property real heldWidth: 0
    property real heldHeight: 0
    // the build took longer than `Theme.placeholderDelay`: the placeholder shows, and the content fades in after it
    property bool slow: false
    // how much of the content shows: it fades in after a placeholder, and shows at once without one
    property real built: ready ? 1 : 0

    width: visible ? (area ? area.width : 0) : heldWidth
    // the height of the area, or without `fillHeight` the content's own
    height: loader.height
    Binding on height {
        when: kept.fillHeight
        value: kept.visible ? (kept.area ? kept.area.height : 0) : kept.heldHeight
    }
    Behavior on built { enabled: kept.slow; NumberAnimation { duration: Theme.fade; easing.type: Easing.InOutQuad } }

    Loader {
        id: loader
        active: !kept.lazy || kept.visited
        asynchronous: true
        width: kept.width
        Binding on height { when: kept.fillHeight; value: kept.height }
        opacity: kept.built
        onLoaded: {
            kept.park()
            kept.loaded()
        }
        onStatusChanged: {
            if (status === Loader.Loading) {
                kept.slow = false
                kept.ready = false
                kept.settle(true)
            }
        }
    }

    function hold() {
        heldWidth = area ? area.width : 0
        heldHeight = area ? area.height : 0
    }
    // out of the window while hidden, back in before it shows
    function park() {
        if (item)
            item.parent = visible ? loader : null
    }
    onShownChanged: if (shown) visited = true
    onSourceChanged: if (source.toString() !== "") loader.setSource(source, properties)
    onVisibleChanged: {
        if (!visible) hold()
        park()
    }
    onMadeChanged: if (made) ready = true
    onReadyChanged: if (ready) settleFrames = 2
    Component.onCompleted: {
        // a Loader that isn't active yet keeps the file and the properties until it is
        if (source.toString() !== "") loader.setSource(source, properties)
        if (shown) visited = true
        if (made) ready = true
        hold()
    }
    Component.onDestruction: settle(false)

    // While the content builds, and for two frames after it is made (the frames that lay it out and draw it), the
    // window is quiet (`Building.quiet`): the parts take their sizes at once instead of growing in. Counted in frames
    // the window draws, not in time.
    property bool settling: false
    property int settleFrames: 0
    function settle(on) {
        if (on === settling) return
        settling = on
        Building.settling += on ? 1 : -1
    }
    onSettleFramesChanged: {
        // out of a window no frame comes: it is quiet no longer
        if (settleFrames === 0 || !Window.window)
            settle(false)
        else
            Window.window.update()
    }
    Connections {
        target: kept.Window.window
        enabled: kept.settleFrames > 0
        function onFrameSwapped() { kept.settleFrames-- }
    }

    // The one timer here is a display rule, not a wait for work: a build that is done within the delay shows no
    // placeholder at all (it would only flash), so the placeholder shows only for a build that is still going on.
    Timer {
        interval: Theme.placeholderDelay
        running: loader.active && !kept.ready && kept.placeholder !== null
        onTriggered: kept.slow = true
    }

    // the placeholder: it fades in while the build goes on, and out when the content is there
    Item {
        id: veil
        objectName: "placeholder"
        readonly property bool wanted: kept.slow && !kept.ready
        width: kept.width
        height: veilContent.item ? veilContent.item.height : 0
        z: 1
        opacity: wanted ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.fade; easing.type: Easing.InOutQuad } }
        Loader {
            id: veilContent
            width: parent.width
            active: veil.wanted || veil.opacity > 0
            sourceComponent: kept.placeholder
        }
    }
}

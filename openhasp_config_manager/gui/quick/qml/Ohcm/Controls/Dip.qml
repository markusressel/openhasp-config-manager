// What an inspector does when another entry comes: `item` dips to `depth` and comes back, each time `key` changes.
// The way down takes a part (`downShare`) of the time of the way up, so the new entry shows quickly.
import QtQuick
import Ohcm

SequentialAnimation {
    id: dip
    property Item item: null
    // changes with the entry shown
    property var key: ""
    property real depth: 0.35
    property real downShare: 0.4

    onKeyChanged: restart()

    NumberAnimation { target: dip.item; property: "opacity"; to: dip.depth; duration: Theme.fade * dip.downShare }
    NumberAnimation { target: dip.item; property: "opacity"; to: 1; duration: Theme.fade }
}

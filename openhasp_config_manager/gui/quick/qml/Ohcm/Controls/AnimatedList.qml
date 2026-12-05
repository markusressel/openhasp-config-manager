// A list that is as high as its rows (it does not scroll), whose rows grow in and fade out while the ones under them
// slide along. While `instant`, rows that are added or moved do so at once (a drag has just placed them).
import QtQuick
import Ohcm

ListView {
    id: list
    property bool instant: false

    interactive: false
    implicitHeight: contentHeight
    height: contentHeight
    Behavior on height { ResizeAnimation {} }

    add: GrowTransition { enabled: !list.instant }
    remove: FadeOutTransition {}
    displaced: SlideTransition {}
    move: SlideTransition { enabled: !list.instant }
    moveDisplaced: SlideTransition { enabled: !list.instant }
}

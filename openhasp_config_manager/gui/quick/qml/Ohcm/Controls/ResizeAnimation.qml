// The animation of something that grows, shrinks or moves (`Theme.resize`, easing out): `Behavior on height {
// ResizeAnimation {} }`. It takes no time while a page or form is built or has just appeared (`Building.quiet`): its
// parts take their sizes at once, so it shows whole instead of growing.
import QtQuick
import Ohcm

NumberAnimation {
    duration: Building.quiet ? 0 : Theme.resize
    easing.type: Easing.OutCubic
}

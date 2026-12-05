// Whether the engine still builds something over several frames (see gui/quick/building.py): a `KeptLoader` shows its
// content only once nothing is built any more, so a page never shows half of itself.
//
// `quiet`: a page or form is being built, or has just appeared. Its parts take their sizes then: a part that grows
// from nothing while the page appears makes the page look cut off. So meanwhile nothing moves (`ResizeAnimation` takes
// no time); what changes after that moves as always.
pragma Singleton
import QtQuick

QtObject {
    readonly property bool busy: ohcmBuilding.busy
    // the `KeptLoader`s whose content builds or has not been drawn for long (see `KeptLoader.settle`)
    property int settling: 0
    readonly property bool quiet: busy || settling > 0
}

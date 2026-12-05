// The tokens of the spike: a small stand-in for xtouch-daemon's `Theme` (its values come from a Python backend there).
// `spikeMotion` is a context property: the driver turns the motion off, as tests do.
pragma Singleton
import QtQuick

QtObject {
    readonly property QtObject colors: QtObject {
        readonly property color window: "#1e1f22"
        readonly property color chrome: "#2b2d30"
        readonly property color panel: "#26282b"
        readonly property color border: "#393b40"
        readonly property color text: "#dfe1e5"
        readonly property color text_muted: "#9da0a8"
        readonly property color accent: "#3574f0"
        readonly property color checked: "#43454a"
        readonly property color hover: "#35373b"
        readonly property color center: "#18191b"
    }
    readonly property QtObject space: QtObject {
        readonly property int xxs: 2
        readonly property int xs: 4
        readonly property int s: 8
        readonly property int m: 12
    }
    readonly property QtObject size: QtObject {
        readonly property int rail: 28
        readonly property int header: 28
        readonly property int handle: 4
        readonly property int placeMinimum: 80
        readonly property int centerMinimum: 200
    }
    readonly property int radius: 4
    readonly property int fontSize: 10
    readonly property bool motion: typeof spikeMotion === "undefined" ? true : spikeMotion
    readonly property int resize: motion ? 200 : 0
    readonly property int fade: motion ? 150 : 0
}

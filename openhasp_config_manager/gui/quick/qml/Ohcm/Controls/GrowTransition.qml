// The transition of something that comes in: it fades in while it grows from `fromScale` to its size. Use it as the
// `add` of a list, or as the `enter` of a popup.
import QtQuick
import Ohcm

Transition {
    property real fromScale: 0.96

    NumberFade { property: "opacity"; from: 0; to: 1 }
    ResizeAnimation { property: "scale"; from: fromScale; to: 1 }
}

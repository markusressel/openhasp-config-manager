// The transition of something that comes without moving: it fades in. Use it as the `enter` of a tooltip.
import QtQuick
import Ohcm

Transition {
    NumberFade { property: "opacity"; from: 0; to: 1 }
}

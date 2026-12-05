// The transition of something that goes: it fades out. Use it as the `remove` of a list, or as the `exit` of a popup.
import QtQuick
import Ohcm

Transition {
    NumberFade { property: "opacity"; to: 0 }
}

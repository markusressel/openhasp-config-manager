// The fill of a control's surface, the one rule of hover and press: its `base` color, a light layer of the text
// color while the mouse is on it (`hovered`) or presses it (`down`), the tint of a selection while it is `selected`.
// `tinted: false` keeps `base` (a fill of its own, e.g. the accent of the button to press).
import QtQuick
import Ohcm

Rectangle {
    property bool down: false
    property bool hovered: false
    property bool selected: false
    property bool tinted: true
    property color base: "transparent"

    // the layers lie on `base`: alone (nearly see-through), the fade from an opaque `base` to them would pass a
    // half-opaque gray, a flash, and end on what is behind the control instead of on the control
    color: !tinted ? base
        : down ? Qt.tint(base, Theme.tint(Theme.colors.text, Theme.layer.press))
        : selected ? Theme.colors.accent_tint
        : hovered ? Qt.tint(base, Theme.tint(Theme.colors.text, Theme.layer.hover)) : base
    Behavior on color { ColorFade {} }
}

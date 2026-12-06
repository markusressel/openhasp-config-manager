// The frame of a field (text field, text area, spin box, drop-down): `fill` in its radius, with an outline that says
// what is up with it: the error color for a `problem`, the focus color and a thick line while it is `focused` (a field
// takes `activeFocus`, since a click focuses it too), a darker line under the mouse (`hovered`). A field you type in
// keeps its fill under the mouse; one that is pressed like a button (`typing: false`) tints it like one.
import QtQuick
import Ohcm
import Ohcm.Controls

SurfaceFill {
    property bool problem: false
    property bool focused: false
    property bool typing: true
    property color fill: Theme.colors.sunken

    radius: Theme.radius.medium
    base: fill
    tinted: !typing
    border.width: problem || focused ? Theme.focusWidth : Theme.borderWidth
    border.color: problem ? Theme.colors.error
        : focused ? Theme.colors.focus
        : hovered ? Theme.colors.text_muted : Theme.colors.control_border
    opacity: enabled ? 1 : Theme.disabledOpacity
    Behavior on border.color { ColorFade {} }
}

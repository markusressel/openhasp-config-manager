// A button with only an icon (`iconName`, an mdi icon); `tip` says what it does, as a tooltip and to screen readers.
import QtQuick
import QtQuick.Controls

ToolButton {
    id: button
    property string iconName
    property string tip
    // the color of the icon; null keeps the one of the style (the text color, the accent while checked)
    property var iconColor: null
    // a circle under the mouse instead of a rounded square: for a button inside a pill, whose shape it keeps
    property bool round: false
    icon.source: iconName !== "" ? "image://icon/" + iconName : ""
    icon.color: iconColor !== null ? iconColor : undefined
    display: AbstractButton.IconOnly
    text: tip
    Accessible.name: tip
    ToolTip.visible: hovered && tip !== ""
    ToolTip.text: tip
    Binding {
        when: button.round
        target: button.background
        property: "radius"
        value: Math.min(button.width, button.height) / 2
    }
}

// A button: outlined on the card, filled in the accent when `highlighted` (the one to press), plain when `flat`.
import QtQuick
import QtQuick.Controls.impl
import QtQuick.Templates as T
import Ohcm
import Ohcm.Controls

T.Button {
    id: control

    implicitWidth: Math.ceil(Math.max(implicitBackgroundWidth + leftInset + rightInset,
                                      implicitContentWidth + leftPadding + rightPadding))
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset,
                             implicitContentHeight + topPadding + bottomPadding)
    padding: Theme.space.xs
    horizontalPadding: Theme.space.m
    spacing: Theme.space.xs
    icon.width: Theme.iconSize.large
    icon.height: Theme.iconSize.large
    hoverEnabled: true

    // the one to press, filled in the accent while it can be pressed; disabled it looks like any other
    readonly property bool filled: highlighted && enabled
    readonly property color ink: !enabled ? Theme.colors.text_muted
        : filled ? Theme.colors.on_accent : flat ? Theme.colors.accent : Theme.colors.text

    contentItem: IconLabel {
        spacing: control.spacing
        mirrored: control.mirrored
        display: control.display
        icon: control.icon
        text: control.text
        font: control.font
        color: control.ink
        defaultIconColor: control.ink
    }

    // the ring of the focus is `on_accent` on a filled button, where the accent itself would vanish
    background: SurfaceFill {
        implicitWidth: Theme.size.buttonMinimum
        implicitHeight: Theme.controlHeight
        radius: Theme.radius.medium
        base: control.filled ? (control.down || control.hovered ? Theme.colors.accent_hover : Theme.colors.accent)
            : control.flat ? "transparent" : Theme.colors.raised
        tinted: !control.filled
        down: control.down
        hovered: control.hovered || control.checked
        border.width: control.visualFocus ? Theme.focusWidth : control.flat || control.filled ? 0 : Theme.borderWidth
        border.color: control.visualFocus ? (control.filled ? Theme.colors.on_accent : Theme.colors.focus)
            : Theme.colors.control_border
        opacity: control.enabled ? 1 : Theme.disabledOpacity
    }
}

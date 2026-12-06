// A switch: its knob slides, and the track fills with the accent.
import QtQuick
import QtQuick.Templates as T
import QtQuick.Controls.impl
import Ohcm
import Ohcm.Controls

T.Switch {
    id: control

    implicitWidth: Math.ceil(Math.max(implicitBackgroundWidth + leftInset + rightInset,
                                      implicitContentWidth + leftPadding + rightPadding))
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset,
                             implicitContentHeight + topPadding + bottomPadding,
                             implicitIndicatorHeight + topPadding + bottomPadding)
    padding: Theme.space.xs
    spacing: Theme.space.s
    hoverEnabled: true

    indicator: Rectangle {
        implicitWidth: Theme.size.switchWidth
        implicitHeight: Theme.size.switchHeight
        x: control.text ? control.leftPadding : control.leftPadding + (control.availableWidth - width) / 2
        y: control.topPadding + (control.availableHeight - height) / 2
        radius: height / 2
        color: control.checked ? Theme.colors.accent : Theme.colors.sunken
        border.width: control.visualFocus ? Theme.focusWidth : Theme.borderWidth
        // the ring of a switch that is on is not the accent of its track, or it would vanish
        border.color: control.visualFocus ? (control.checked ? Theme.colors.on_accent : Theme.colors.focus)
            : control.checked ? Theme.colors.accent : Theme.colors.control_border
        opacity: control.enabled ? 1 : Theme.disabledOpacity
        Behavior on color { ColorFade {} }

        Rectangle {
            readonly property real travel: parent.width - width - 2 * Theme.size.switchInset
            x: Theme.size.switchInset + Math.max(0, Math.min(1, control.visualPosition)) * travel
            y: (parent.height - height) / 2
            width: control.down ? Theme.size.switchKnobPressed : Theme.size.switchKnob
            height: Theme.size.switchKnob
            radius: height / 2
            color: control.checked ? Theme.colors.on_accent : Theme.colors.control_border
            Behavior on x { enabled: !control.down; ResizeAnimation {} }
            Behavior on width { NumberFade {} }
            Behavior on color { ColorFade {} }
        }
    }

    contentItem: CheckLabel {
        leftPadding: control.indicator ? control.indicator.width + control.spacing : 0
        text: control.text
        font: control.font
        color: control.enabled ? Theme.colors.text : Theme.colors.text_muted
    }
}

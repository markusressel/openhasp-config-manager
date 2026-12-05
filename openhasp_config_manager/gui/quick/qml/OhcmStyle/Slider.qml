// A slider: a thin track filled with the accent up to a round handle; the wheel moves it only while it has the focus.
import QtQuick
import QtQuick.Templates as T
import Ohcm
import Ohcm.Controls

T.Slider {
    id: control
    implicitWidth: Math.max(implicitBackgroundWidth + leftInset + rightInset,
                            implicitHandleWidth + leftPadding + rightPadding)
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset,
                             implicitHandleHeight + topPadding + bottomPadding)
    padding: Theme.space.xs
    wheelEnabled: activeFocus
    hoverEnabled: true

    handle: Rectangle {
        x: Math.round(control.leftPadding + (control.horizontal ? control.visualPosition * (control.availableWidth - width) : (control.availableWidth - width) / 2))
        y: Math.round(control.topPadding + (control.horizontal ? (control.availableHeight - height) / 2 : control.visualPosition * (control.availableHeight - height)))
        implicitWidth: Theme.size.sliderHandle
        implicitHeight: Theme.size.sliderHandle
        radius: width / 2
        color: Theme.colors.accent
        scale: control.pressed ? 1.25 : control.hovered ? 1.1 : 1
        // the ring is `on_accent`: the accent itself would vanish on the handle
        border.width: control.visualFocus ? Theme.focusWidth : 0
        border.color: Theme.colors.on_accent
        opacity: control.enabled ? 1 : Theme.disabledOpacity
        Behavior on scale { NumberFade {} }
    }

    background: Rectangle {
        x: control.leftPadding + (control.horizontal ? 0 : (control.availableWidth - width) / 2)
        y: control.topPadding + (control.horizontal ? (control.availableHeight - height) / 2 : 0)
        implicitWidth: control.horizontal ? Theme.size.sliderLength : Theme.size.sliderTrack
        implicitHeight: control.horizontal ? Theme.size.sliderTrack : Theme.size.sliderLength
        width: control.horizontal ? control.availableWidth : implicitWidth
        height: control.horizontal ? implicitHeight : control.availableHeight
        radius: Theme.size.sliderTrack / 2
        color: Theme.colors.control_border
        scale: control.horizontal && control.mirrored ? -1 : 1
        opacity: control.enabled ? 1 : Theme.disabledOpacity
        Rectangle {
            y: control.horizontal ? 0 : Math.round(control.visualPosition * parent.height)
            width: control.horizontal ? Math.round(control.position * parent.width) : Theme.size.sliderTrack
            height: control.horizontal ? Theme.size.sliderTrack : Math.round(control.position * parent.height)
            radius: parent.radius
            color: Theme.colors.accent
        }
    }
}

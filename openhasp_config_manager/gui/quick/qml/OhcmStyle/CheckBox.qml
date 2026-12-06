// A check box: a box that fills with the accent and shows a tick (or a dash for a part of its children).
import QtQuick
import QtQuick.Templates as T
import QtQuick.Controls.impl
import Ohcm
import Ohcm.Controls

T.CheckBox {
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
        implicitWidth: Theme.size.checkBox
        implicitHeight: Theme.size.checkBox
        x: control.text ? control.leftPadding : control.leftPadding + (control.availableWidth - width) / 2
        y: control.topPadding + (control.availableHeight - height) / 2
        radius: Theme.radius.small
        color: control.checkState !== Qt.Unchecked ? Theme.colors.accent : Theme.colors.sunken
        border.width: control.visualFocus ? Theme.focusWidth : Theme.borderWidth
        // the ring of a box that is on is not the accent of its fill, or it would vanish
        border.color: control.visualFocus ? (control.checkState !== Qt.Unchecked ? Theme.colors.on_accent : Theme.colors.focus)
            : control.checkState !== Qt.Unchecked ? Theme.colors.accent : Theme.colors.control_border
        opacity: control.enabled ? 1 : Theme.disabledOpacity
        Behavior on color { ColorFade {} }

        Icon {
            anchors.centerIn: parent
            size: Theme.iconSize.small
            name: control.checkState === Qt.PartiallyChecked ? "minus" : "check"
            color: Theme.colors.on_accent
            opacity: control.checkState !== Qt.Unchecked ? 1 : 0
            scale: control.checkState !== Qt.Unchecked ? 1 : 0.6
            Behavior on opacity { NumberFade {} }
            Behavior on scale { NumberAnimation { duration: Theme.resize; easing.type: Easing.OutBack } }
        }
    }

    contentItem: CheckLabel {
        leftPadding: control.indicator ? control.indicator.width + control.spacing : 0
        text: control.text
        font: control.font
        color: control.enabled ? Theme.colors.text : Theme.colors.text_muted
    }
}

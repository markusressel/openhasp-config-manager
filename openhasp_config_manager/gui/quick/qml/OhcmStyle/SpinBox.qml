// A number: typed in, or stepped with the buttons, the arrow keys or the wheel (only while it has the focus).
import QtQuick
import QtQuick.Controls.impl
import QtQuick.Templates as T
import Ohcm
import Ohcm.Controls

T.SpinBox {
    id: control
    property bool problem: false

    implicitWidth: Math.max(implicitBackgroundWidth + leftInset + rightInset,
                            contentItem.implicitWidth + leftPadding + rightPadding)
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset,
                             implicitContentHeight + topPadding + bottomPadding,
                             up.implicitIndicatorHeight, down.implicitIndicatorHeight)
    leftPadding: Theme.space.s
    rightPadding: up.indicator.width * 2 + Theme.space.xs
    editable: true
    wheelEnabled: activeFocus
    hoverEnabled: true

    validator: IntValidator {
        locale: control.locale.name
        bottom: Math.min(control.from, control.to)
        top: Math.max(control.from, control.to)
    }

    contentItem: TextInput {
        z: 2
        text: control.displayText
        clip: width < implicitWidth
        font: control.font
        color: control.enabled ? Theme.colors.text : Theme.colors.text_muted
        selectionColor: Theme.colors.accent
        selectedTextColor: Theme.colors.on_accent
        verticalAlignment: Qt.AlignVCenter
        readOnly: !control.editable
        validator: control.validator
        inputMethodHints: control.inputMethodHints
        selectByMouse: true
    }

    component Step: SurfaceFill {
        property bool pressed
        property string glyph
        implicitWidth: Theme.size.stepWidth
        implicitHeight: Theme.controlHeight - 2 * Theme.space.xxs
        y: Theme.space.xxs
        radius: Theme.radius.small
        down: pressed
        Icon {
            anchors.centerIn: parent
            name: parent.glyph
            color: control.enabled ? Theme.colors.text_muted : Theme.colors.border
        }
    }

    up.indicator: Step {
        x: control.width - width - Theme.space.xxs
        pressed: control.up.pressed
        hovered: control.up.hovered
        glyph: "plus"
    }
    down.indicator: Step {
        x: control.width - 2 * width - Theme.space.xxs
        pressed: control.down.pressed
        hovered: control.down.hovered
        glyph: "minus"
    }

    background: FieldFrame {
        implicitWidth: Theme.size.spinBoxWidth
        implicitHeight: Theme.controlHeight
        problem: control.problem
        focused: control.activeFocus
        hovered: control.hovered
    }
}

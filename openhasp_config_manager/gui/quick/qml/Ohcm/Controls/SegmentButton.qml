// A button of a `SegmentGroup`: an icon and a text, in the accent while it is on (the thumb of the group is behind
// it), in the color of the text while it is off, muted while it can't be pressed. While it is not `shown` it grows
// away sideways and fades, and the buttons next to it slide along.
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.impl
import Ohcm

AbstractButton {
    id: button
    property string iconName: ""
    property bool shown: true
    // what the window says about it while the mouse is on it
    property string tip: ""
    readonly property color ink: !enabled ? Theme.colors.text_muted : checked ? Theme.colors.accent : Theme.colors.text

    height: parent ? parent.height : implicitHeight
    implicitHeight: Theme.controlHeight - 2 * Theme.size.segmentInset
    implicitWidth: Math.ceil(content.implicitWidth + leftPadding + rightPadding)
    width: shown ? implicitWidth : 0
    visible: width > 0
    clip: true
    opacity: shown ? 1 : 0
    Behavior on opacity { NumberFade {} }
    Behavior on width { ResizeAnimation {} }
    leftPadding: Theme.space.m
    rightPadding: Theme.space.m
    hoverEnabled: true
    Accessible.role: Accessible.RadioButton
    Accessible.checked: checked

    contentItem: Item {
        Row {
            id: content
            anchors.centerIn: parent
            spacing: Theme.space.xs
            Icon {
                anchors.verticalCenter: parent.verticalCenter
                name: button.iconName
                color: button.ink
                Behavior on color { ColorFade {} }
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: button.text
                color: button.ink
                font.pointSize: Theme.fontSize.body
                font.bold: button.checked
                Behavior on color { ColorFade {} }
            }
        }
    }

    // under the mouse a light tint; the thumb of the group is the fill of the one that is on
    background: SurfaceFill {
        radius: Theme.size.segmentRadius
        tinted: !button.checked && button.enabled
        down: button.down
        hovered: button.hovered
        border.width: button.visualFocus ? Theme.focusWidth : 0
        border.color: Theme.colors.focus
    }
}

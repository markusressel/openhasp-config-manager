// A pill: a short state in a tone (`good`, `warn`, `bad`, `neutral`, or `accent`), on a tint of it. With `clickable`
// it is a button (Tab reaches it, Space and Enter press it), e.g. to open a popover with the details.
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.impl
import Ohcm

AbstractButton {
    id: pill
    property string tone: "neutral"
    property bool clickable: false
    property string iconName: ""
    readonly property color hue: Theme.tone(tone)

    // a pill never looks disabled: its tone says what it is, clickable or not
    focusPolicy: clickable ? Qt.StrongFocus : Qt.NoFocus
    hoverEnabled: clickable
    leftPadding: Theme.space.s
    rightPadding: Theme.space.s
    topPadding: Theme.space.xxs
    bottomPadding: Theme.space.xxs
    spacing: Theme.space.xs
    implicitWidth: Math.ceil(contentItem.implicitWidth + leftPadding + rightPadding)
    implicitHeight: Math.max(Theme.size.pillHeight, contentItem.implicitHeight + topPadding + bottomPadding)
    Accessible.role: clickable ? Accessible.Button : Accessible.StaticText

    contentItem: Row {
        spacing: pill.spacing
        Icon {
            anchors.verticalCenter: parent.verticalCenter
            name: pill.iconName
            size: Theme.iconSize.small
            color: pill.hue
        }
        FadeText {
            anchors.verticalCenter: parent.verticalCenter
            text: pill.text
            color: pill.hue
            bold: true
        }
    }

    background: Rectangle {
        radius: Theme.radius.pill
        color: Theme.tint(pill.hue, pill.down ? Theme.wash.press : pill.hovered ? Theme.wash.hover : Theme.wash.rest)
        border.width: pill.visualFocus ? Theme.focusWidth : 0
        border.color: Theme.colors.focus
        Behavior on color { ColorFade {} }
    }
}

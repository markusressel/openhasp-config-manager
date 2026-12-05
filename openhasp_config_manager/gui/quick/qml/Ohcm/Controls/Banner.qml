// A note across a page or card, with a line in its tone at the left: `warn`, `bad`, `good` or `neutral`.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm

Rectangle {
    id: banner
    property string tone: "neutral"
    property alias text: label.text
    default property alias actions: row.data
    readonly property color hue: Theme.tone(tone)

    implicitHeight: layout.implicitHeight + 2 * Theme.space.s
    implicitWidth: Math.ceil(layout.implicitWidth + 2 * Theme.space.m)
    radius: Theme.radius.small
    color: Theme.tint(hue, Theme.wash.rest)
    Rectangle { width: 3; height: parent.height; color: banner.hue; radius: 1 }

    RowLayout {
        id: layout
        anchors.fill: parent
        anchors.leftMargin: Theme.space.m
        anchors.rightMargin: Theme.space.s
        spacing: Theme.space.s
        Label {
            id: label
            wrapMode: Text.Wrap
            Layout.fillWidth: true
        }
        Row { id: row; spacing: Theme.space.xs }
    }
}

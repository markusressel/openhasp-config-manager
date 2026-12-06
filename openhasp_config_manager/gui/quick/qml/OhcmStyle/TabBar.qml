// A row of tabs with a line under them, and the accent line that glides to the tab that is on.
import QtQuick
import QtQuick.Templates as T
import Ohcm
import Ohcm.Controls

T.TabBar {
    id: control
    implicitWidth: Math.max(implicitBackgroundWidth + leftInset + rightInset, contentWidth + leftPadding + rightPadding)
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset, contentHeight + topPadding + bottomPadding)
    spacing: Theme.space.xs

    contentItem: ListView {
        model: control.contentModel
        currentIndex: control.currentIndex
        spacing: control.spacing
        orientation: ListView.Horizontal
        boundsBehavior: Flickable.StopAtBounds
        flickableDirection: Flickable.AutoFlickIfNeeded
        snapMode: ListView.SnapToItem
        highlightMoveDuration: Theme.resize
        highlightResizeDuration: Theme.resize
        highlightFollowsCurrentItem: true
        highlight: Item {
            z: 2
            Rectangle {
                height: 2
                width: parent.width
                y: parent.height - height
                color: Theme.colors.accent
            }
        }
    }

    background: Rectangle {
        color: "transparent"
        Divider { anchors.bottom: parent.bottom }
    }
}

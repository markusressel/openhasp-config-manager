// Panes side by side or one above the other, with a handle between them that shows under the mouse.
import QtQuick
import QtQuick.Templates as T
import Ohcm
import Ohcm.Controls

T.SplitView {
    id: control
    implicitWidth: Math.max(implicitBackgroundWidth + leftInset + rightInset, implicitContentWidth + leftPadding + rightPadding)
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset, implicitContentHeight + topPadding + bottomPadding)

    handle: Rectangle {
        implicitWidth: control.orientation === Qt.Horizontal ? Theme.size.splitHandle : control.width
        implicitHeight: control.orientation === Qt.Horizontal ? control.height : Theme.size.splitHandle
        color: T.SplitHandle.pressed ? Theme.colors.accent
            : T.SplitHandle.hovered ? Theme.tint(Theme.colors.accent, Theme.wash.outline) : "transparent"
        Behavior on color { ColorFade {} }
        Divider {
            anchors.centerIn: parent
            vertical: control.orientation === Qt.Horizontal
        }
    }
}

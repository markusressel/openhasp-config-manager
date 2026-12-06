// What the view of a part shows until Phase 2 of the move to Qt Quick builds it: its icon and what comes here.
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

PartScope {
    id: placeholder
    property string icon: ""
    property string text: ""

    implicitHeight: Theme.controlHeight * 3

    Column {
        x: Math.round((parent.width - width) / 2)
        y: Math.round((parent.height - height) / 2)
        width: Math.min(Math.ceil(caption.implicitWidth), Math.max(0, placeholder.width - 2 * Theme.space.m))
        spacing: Theme.space.xs
        Icon {
            x: Math.round((parent.width - width) / 2)
            name: placeholder.icon
            size: Theme.iconSize.xlarge
            color: Theme.colors.text_muted
        }
        Label {
            id: caption
            objectName: "placeholder_" + placeholder.part
            width: parent.width
            height: Math.ceil(implicitHeight)
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            text: placeholder.text
            color: Theme.colors.text_muted
        }
    }
}

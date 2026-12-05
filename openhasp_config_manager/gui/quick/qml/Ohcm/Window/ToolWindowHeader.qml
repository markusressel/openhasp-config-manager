// The header of a tool window: its title, a button with the menu of the view (*Move to*), and one that closes it.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Chrome {
    id: header
    required property Item area
    required property string name
    required property var row

    objectName: "toolHeader_" + name
    implicitHeight: Theme.size.toolHeader
    edge: "bottom"

    RowLayout {
        anchors { fill: parent; leftMargin: Theme.space.s; rightMargin: Theme.space.xxs; bottomMargin: 1 }
        spacing: Theme.space.xxs

        Label {
            Layout.fillWidth: true
            text: header.row.title
            font.bold: true
            font.pointSize: Theme.fontSize.caption
            color: Theme.colors.text_muted
            elide: Text.ElideRight
        }
        IconButton {
            id: more
            objectName: "toolMore_" + header.name
            implicitWidth: Theme.size.pillHeight
            implicitHeight: Theme.size.pillHeight
            iconName: "dots-vertical"
            tip: "Move " + header.row.title + " to another place"
            icon.width: Theme.iconSize.medium
            icon.height: Theme.iconSize.medium
            onClicked: header.area.openMenu(header.name, more, 0, more.height)
        }
        IconButton {
            objectName: "toolHide_" + header.name
            implicitWidth: Theme.size.pillHeight
            implicitHeight: Theme.size.pillHeight
            iconName: "minus"
            tip: "Close " + header.row.title + ": its button on the rail opens it again"
            icon.width: Theme.iconSize.medium
            icon.height: Theme.iconSize.medium
            onClicked: header.area.tools.close(header.name)
        }
    }
}

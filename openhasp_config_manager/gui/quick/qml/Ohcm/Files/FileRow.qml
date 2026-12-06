// A row of the Files tree (and a sample of it in the legend): indented by its depth, the chevron of a folder, its icon, its
// name (in the accent if it has objects on the page shown, bold if new objects go into it, muted if not in the draft,
// italic if not used) and what the second column says, at the right. The name gets the room it needs, the second
// column the rest, but at least a third (it is shortened, then the name).
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

Item {
    id: fileRow
    required property var row
    property bool selected: false
    property bool hovered: false
    // where the chevron ends: a click left of it opens or closes the folder
    readonly property int chevronEnd: chevron.x + chevron.width

    readonly property int indent: row.depth * Theme.space.l
    readonly property int gap: Theme.space.s
    // what the name and the second column share
    readonly property int available: Math.max(0, width - names.x - Theme.space.s)
    readonly property int nameNeeds: Math.ceil(nameText.implicitWidth)
    readonly property int secondWidth: row.second === "" ? 0
        : Math.min(Math.ceil(secondText.implicitWidth),
                   Math.max(available - nameNeeds - gap, Math.floor(available / 3)))

    function colorOf(tone) {
        return tone === "accent" ? Theme.colors.accent : tone === "muted" ? Theme.colors.text_muted : Theme.colors.text
    }

    implicitHeight: Math.ceil(Math.max(nameText.implicitHeight, Theme.iconSize.medium)) + 2 * Theme.space.xs
    implicitWidth: names.x + nameNeeds + Theme.space.s
        + (row.second === "" ? 0 : gap + Math.ceil(secondText.implicitWidth))

    SurfaceFill {
        anchors.fill: parent
        radius: Theme.radius.small
        selected: fileRow.selected
        hovered: fileRow.hovered
    }

    Item {
        id: chevron
        x: Theme.space.xs + fileRow.indent
        width: Theme.iconSize.medium
        height: parent.height
        Icon {
            anchors.centerIn: parent
            name: fileRow.row.folder ? "chevron-right" : ""
            color: Theme.colors.text_muted
            rotation: fileRow.row.expanded ? 90 : 0
            Behavior on rotation { ResizeAnimation {} }
        }
    }
    Icon {
        id: icon
        x: chevron.x + chevron.width + Theme.space.xxs
        y: Math.round((parent.height - height) / 2)
        name: fileRow.row.icon
        color: fileRow.colorOf(fileRow.row.iconTone)
        Behavior on color { ColorFade {} }
    }
    Item {
        id: names
        x: icon.x + icon.width + Theme.space.xs
        width: fileRow.available
        height: parent.height
        Text {
            id: nameText
            width: Math.max(0, fileRow.available - fileRow.secondWidth - (fileRow.secondWidth > 0 ? fileRow.gap : 0))
            anchors.verticalCenter: parent.verticalCenter
            text: fileRow.row.name
            elide: Text.ElideRight
            font.pointSize: Theme.fontSize.body
            font.bold: fileRow.row.bold
            font.italic: fileRow.row.italic
            color: fileRow.colorOf(fileRow.row.tone)
            Behavior on color { ColorFade {} }
        }
        Text {
            id: secondText
            width: fileRow.secondWidth
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            text: fileRow.row.second
            elide: Text.ElideRight
            horizontalAlignment: Text.AlignRight
            color: Theme.colors.text_muted
            font.pointSize: Theme.fontSize.caption
        }
    }
}

// What the colors and the second column of the Files tree mean: sample rows, each with its explanation under it, then
// what the second column says.
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

Column {
    id: legend
    required property QtObject files

    objectName: "filesLegend"
    spacing: Theme.space.xs
    topPadding: Theme.space.xs
    bottomPadding: Theme.space.s

    Repeater {
        model: legend.files.legend
        Column {
            required property var modelData
            width: legend.width
            FileRow {
                width: parent.width
                row: parent.modelData
            }
            Label {
                width: parent.width
                leftPadding: Theme.space.xs + Theme.iconSize.medium + Theme.space.xxs
                rightPadding: Theme.space.s
                text: parent.modelData.text
                wrapMode: Text.Wrap
                color: Theme.colors.text_muted
                font.pointSize: Theme.fontSize.caption
            }
        }
    }
    Label {
        width: legend.width
        leftPadding: Theme.space.xs
        topPadding: Theme.space.xs
        text: "Second column"
        font.bold: true
    }
    Repeater {
        model: legend.files.legendColumn
        Label {
            required property string modelData
            width: legend.width
            leftPadding: Theme.space.xs
            rightPadding: Theme.space.s
            text: "• " + modelData
            wrapMode: Text.Wrap
            color: Theme.colors.text_muted
            font.pointSize: Theme.fontSize.caption
        }
    }
    Divider { width: legend.width }
}

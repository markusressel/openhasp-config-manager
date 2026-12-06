// A title with a muted line of `detail` under it, for the entry of a menu. The detail is hidden while it is empty; it is
// rich text that names theme colors as `@error` (`rich`), or plain text.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm

ColumnLayout {
    id: block
    property alias title: titleText.text
    property alias font: titleText.font
    property alias titleColor: titleText.color
    property alias elide: titleText.elide
    property string detail: ""
    property bool rich: true
    property real detailWidth: Infinity  // the widest the detail gets before it wraps

    spacing: 0
    Text {
        id: titleText
        font.pointSize: Theme.fontSize.body
        font.bold: true
        color: Theme.colors.text
        Layout.fillWidth: true
        Layout.alignment: Qt.AlignLeft
    }
    Text {
        visible: block.detail !== ""
        text: block.rich ? Theme.rich(block.detail) : block.detail
        textFormat: block.rich ? Text.RichText : Text.PlainText
        wrapMode: Text.Wrap
        color: Theme.colors.text_muted
        font.pointSize: Theme.fontSize.caption
        Layout.fillWidth: true
        Layout.alignment: Qt.AlignLeft
        Layout.maximumWidth: block.detailWidth
    }
}

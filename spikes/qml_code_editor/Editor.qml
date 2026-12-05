import QtQuick

// The spike's editor: a TextEdit in a Flickable, with a gutter of line numbers that Python paints from the layout
// of the document (`gutter.lines`, the top of each visible line in the coordinates of the text).
Item {
    id: root
    width: 900
    height: 700
    property alias edit: edit
    property alias flick: flick
    property var gutterLines: []

    Rectangle { anchors.fill: parent; color: "#1e1f22" }

    Item {
        id: gutter
        objectName: "gutter"
        width: 56
        height: parent.height
        clip: true
        Repeater {
            model: root.gutterLines
            Text {
                required property var modelData
                x: 4
                width: 44
                horizontalAlignment: Text.AlignRight
                y: modelData.y - flick.contentY
                text: modelData.number
                color: "#6f737a"
                font: edit.font
            }
        }
    }

    Flickable {
        id: flick
        objectName: "flick"
        anchors.fill: parent
        anchors.leftMargin: gutter.width
        contentWidth: edit.contentWidth
        contentHeight: edit.contentHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        TextEdit {
            id: edit
            objectName: "edit"
            width: flick.width
            color: "#bcbec4"
            selectionColor: "#214283"
            font.family: "monospace"
            font.pixelSize: 13
            wrapMode: TextEdit.NoWrap
            focus: true
            persistentSelection: true
        }
    }
}

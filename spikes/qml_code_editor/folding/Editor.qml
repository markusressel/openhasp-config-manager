import QtQuick

// Spike 2's editor: Spike 1's TextEdit in a Flickable, showing the projection of the file (`FoldedText`). The gutter shows the
// file's line numbers and fold markers that Python computes from the layout (`gutterLines`); a click on a marker folds or
// unfolds its object. Undo and redo go to Python, the document's own undo is off.
Item {
    id: root
    width: 900
    height: 700
    property alias edit: edit
    property alias flick: flick
    property var gutterLines: []
    property var controller: null

    Rectangle { anchors.fill: parent; color: "#1e1f22" }

    Item {
        id: gutter
        objectName: "gutter"
        width: 72
        height: parent.height
        clip: true
        Repeater {
            model: root.gutterLines
            Item {
                required property var modelData
                y: modelData.y - flick.contentY
                width: gutter.width
                height: modelData.height
                Text {
                    x: 4
                    width: 44
                    horizontalAlignment: Text.AlignRight
                    text: modelData.number
                    color: "#6f737a"
                    font: edit.font
                }
                Text {
                    x: 54
                    visible: modelData.marker !== ""
                    text: modelData.marker
                    color: modelData.marker === "▸" ? "#e0a050" : "#6f737a"
                    font.pixelSize: edit.font.pixelSize
                    MouseArea {
                        anchors.fill: parent
                        anchors.margins: -3
                        onClicked: root.controller.toggleLine(modelData.line)
                    }
                }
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
            Keys.onPressed: event => {
                if (event.matches(StandardKey.Undo)) {
                    root.controller.undo();
                    event.accepted = true;
                } else if (event.matches(StandardKey.Redo)) {
                    root.controller.redo();
                    event.accepted = true;
                }
            }
        }
    }
}

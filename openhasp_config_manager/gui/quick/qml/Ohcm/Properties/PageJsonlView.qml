// The Page JSONL view: the objects of the page as they are rendered, a line each (`app.properties.pageJsonl`, see
// properties/page_jsonl.py), highlighted. The lines of the selected objects are marked and scrolled to, those of other
// files dimmed. A line can be selected and copied; the button in the header copies all of them. Its font is that of
// the code views: Ctrl+wheel zooms it.
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls
import Ohcm.Window

PartScope {
    id: root
    part: "properties"
    readonly property QtObject jsonl: app.properties.pageJsonl

    implicitWidth: Theme.size.dialogWidth
    implicitHeight: Theme.controlHeight * 6

    // the colors of the syntax follow the theme
    Component.onCompleted: jsonl.setDark(Theme.dark)
    Connections {
        target: Theme
        function onDarkChanged() { root.jsonl.setDark(Theme.dark) }
    }

    FontMetrics {
        id: metrics
        font.family: Theme.codeFont
        font.pointSize: root.app.codeFont.size * Theme.scale
    }

    Label {
        objectName: "pageJsonl_placeholder"
        anchors.centerIn: parent
        visible: root.jsonl.placeholder !== ""
        text: root.jsonl.placeholder
        color: Theme.colors.text_muted
    }

    ListView {
        id: lines
        objectName: "pageJsonl_lines"
        anchors.fill: parent
        anchors.margins: Theme.space.xs
        clip: true
        model: root.jsonl.rows
        boundsBehavior: Flickable.StopAtBounds
        flickableDirection: Flickable.AutoFlickIfNeeded
        contentWidth: Math.ceil(root.jsonl.columns * metrics.averageCharacterWidth) + 2 * Theme.space.s
        ScrollBar.vertical: ScrollBar { }
        ScrollBar.horizontal: ScrollBar { }
        // Ctrl+wheel zooms the text, with the code views (`app.codeFont`)
        WheelHandler {
            acceptedModifiers: Qt.ControlModifier
            onWheel: event => root.app.codeFont.zoom(event.angleDelta.y > 0 ? 1 : -1)
        }

        // the first selected line comes into view
        Connections {
            target: root.jsonl
            function onFirstSelectedChanged() {
                if (root.jsonl.firstSelected >= 0) lines.positionViewAtIndex(root.jsonl.firstSelected, ListView.Contain)
            }
        }

        delegate: Rectangle {
            id: line
            required property string key
            required property var row
            objectName: "pageJsonl_line"
            width: Math.max(lines.width, lines.contentWidth)
            height: Math.ceil(text.implicitHeight)
            color: row.selected ? Theme.colors.accent_tint : "transparent"
            Behavior on color { ColorFade {} }
            TextEdit {
                id: text
                x: Theme.space.s
                readOnly: true
                selectByMouse: true
                textFormat: TextEdit.RichText
                font.family: Theme.codeFont
                font.pointSize: root.app.codeFont.size * Theme.scale
                color: Theme.colors.text
                selectionColor: Theme.colors.accent
                selectedTextColor: Theme.colors.on_accent
                text: line.row.html
                // the lines of other files fade back
                opacity: line.row.dimmed ? Theme.disabledOpacity * Theme.disabledOpacity : 1
                Behavior on opacity { NumberFade {} }
            }
        }
    }
}

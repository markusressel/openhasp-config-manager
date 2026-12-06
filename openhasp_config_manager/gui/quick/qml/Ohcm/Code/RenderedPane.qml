// The rendered view of the Code view (`app.code.rendered`): the objects of the file of the current tab as the draft
// rendered them (templates filled in), read-only and colored as JSONL, the lines of the selected objects marked. A banner
// says when the file has changes that aren't in it yet; without a file a placeholder says why.
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

Rectangle {
    id: pane
    required property QtObject code
    readonly property var rendered: code.rendered

    objectName: "renderedPane"
    color: Theme.colors.sunken
    clip: true

    // the highlighter is attached before the text (Spike 1); a new theme colors the text again by loading it again
    function load() {
        code.highlightRendered(text)
        text.text = pane.rendered.text
    }
    Component.onCompleted: load()
    Connections {
        target: Theme
        function onDarkChanged() { pane.load() }
    }
    Connections {
        target: pane.code
        function onRenderedChanged() {
            if (text.text !== pane.rendered.text) text.text = pane.rendered.text
            if (pane.rendered.scroll) pane.reveal(pane.rendered.selected[0])
        }
    }
    // the line at a position of the text shows (the first selected object)
    function reveal(position) {
        const at = text.positionToRectangle(position)
        if (at.y < flick.contentY || at.y + at.height > flick.contentY + flick.height)
            flick.contentY = Math.round(Math.max(0, Math.min(at.y - flick.height / 3, flick.contentHeight - flick.height)))
    }

    Column {
        id: top
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: Theme.space.xs }
        BannerReveal {
            width: parent.width
            bannerName: "renderedOutOfDate"
            shown: pane.rendered.outOfDate && pane.rendered.text !== ""
            tone: "warn"
            text: pane.code.outOfDateText
        }
    }

    Label {
        objectName: "renderedPlaceholder"
        anchors.centerIn: parent
        width: parent.width - 2 * Theme.space.l
        visible: pane.rendered.text === ""
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        text: pane.rendered.placeholder
        color: Theme.colors.text_muted
    }

    Flickable {
        id: flick
        objectName: "renderedFlick"
        visible: pane.rendered.text !== ""
        anchors { fill: parent; topMargin: top.height > 0 ? top.height + Theme.space.xs : 0 }
        leftMargin: Theme.space.s
        contentWidth: Math.max(text.contentWidth + Theme.space.xl, width - Theme.space.s)
        contentHeight: text.contentHeight + Theme.space.xl
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { }
        ScrollBar.horizontal: ScrollBar { }
        // Ctrl+wheel zooms the text, like in the source editor (one size for all code views)
        WheelHandler {
            acceptedModifiers: Qt.ControlModifier
            onWheel: event => pane.code.zoom(event.angleDelta.y > 0 ? 1 : -1)
        }

        Repeater {
            model: pane.rendered.selected
            Rectangle {
                required property int modelData
                objectName: "renderedSelected"
                readonly property rect at: { void text.text; void text.contentHeight; return text.positionToRectangle(modelData) }
                z: -1
                x: -flick.leftMargin
                y: Math.round(at.y)
                width: flick.contentWidth + flick.leftMargin
                height: Math.round(at.height)
                color: Theme.tint(Theme.colors.accent, Theme.wash.hover)
            }
        }

        TextEdit {
            id: text
            objectName: "renderedText"
            readOnly: true
            selectByMouse: true
            textFormat: TextEdit.PlainText
            wrapMode: pane.code.wordWrap ? TextEdit.Wrap : TextEdit.NoWrap
            width: pane.code.wordWrap ? flick.width - Theme.space.s : implicitWidth
            color: Theme.colors.text
            selectionColor: Theme.colors.accent_tint
            selectedTextColor: Theme.colors.text
            font.family: pane.code.fontFamily
            font.pointSize: pane.code.fontSize * Theme.scale
        }
    }
}

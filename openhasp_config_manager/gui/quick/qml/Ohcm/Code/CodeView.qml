// The Code view (`app.code`, gui/quick/code/backend.py): the text editor of the open files (Source), the objects of the
// current file as the draft rendered them (Rendered), or both (Split, side by side or one above the other). A bar on top
// switches; its menu has the options of the editor. Only what the mode shows is built.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls
import Ohcm.Window

PartScope {
    id: view
    readonly property QtObject code: app.code
    readonly property bool showsSource: code.mode !== "rendered"
    readonly property bool showsRendered: code.mode !== "source"
    readonly property bool split: code.mode === "split"

    part: "code"

    // the back and forward buttons of the mouse go through the jumps anywhere over the view, as in the widget window
    TapHandler {
        objectName: "codeBackForward"
        acceptedButtons: Qt.BackButton | Qt.ForwardButton
        onTapped: (point, button) => button === Qt.BackButton ? view.code.goBack() : view.code.goForward()
    }

    Component.onCompleted: code.setDark(Theme.dark)
    Connections {
        target: Theme
        function onDarkChanged() { view.code.setDark(Theme.dark) }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: Math.ceil(bar.implicitHeight) + 2 * Theme.space.xxs
            color: Theme.colors.surface
            RowLayout {
                id: bar
                anchors { fill: parent; leftMargin: Theme.space.s; rightMargin: Theme.space.xs }
                spacing: Theme.space.xs
                Segmented {
                    objectName: "codeMode"
                    takesFocus: false
                    items: [
                        {value: "source", text: "Source", checked: view.code.mode === "source", tip: "The file as written"},
                        {value: "split", text: "Split", checked: view.code.mode === "split", tip: "Source and rendered"},
                        {value: "rendered", text: "Rendered", checked: view.code.mode === "rendered",
                         tip: "The objects of the file as the draft rendered them"}
                    ]
                    onPicked: value => view.code.setMode(value)
                }
                Item { Layout.fillWidth: true }
                IconButton {
                    objectName: "codeOrientation"
                    visible: view.split
                    focusPolicy: Qt.NoFocus
                    iconName: view.code.vertical ? "view-split-horizontal" : "view-split-vertical"
                    tip: view.code.vertical ? "Side by side" : "One above the other"
                    onClicked: view.code.toggleOrientation()
                }
                IconButton {
                    id: optionsButton
                    objectName: "codeOptions"
                    focusPolicy: Qt.NoFocus
                    iconName: "dots-vertical"
                    tip: "Options"
                    onClicked: options.popup(optionsButton, 0, optionsButton.height)
                }
                Menu {
                    id: options
                    objectName: "codeOptionsMenu"
                    MenuItem {
                        text: "Word wrap"
                        checkable: true
                        checked: view.code.wordWrap
                        onTriggered: view.code.setWordWrap(checked)
                    }
                    MenuItem {
                        text: "Show whitespace"
                        checkable: true
                        checked: view.code.showWhitespace
                        onTriggered: view.code.setShowWhitespace(checked)
                    }
                    MenuItem {
                        text: "Show template values"
                        checkable: true
                        checked: view.code.templateValues
                        onTriggered: view.code.setTemplateValues(checked)
                    }
                    MenuSeparator { }
                    MenuItem { text: "Find…\tCtrl+F"; enabled: view.code.hasFiles; onTriggered: view.code.openFind() }
                    MenuItem { text: "Reset zoom"; onTriggered: view.code.resetZoom() }
                }
            }
            Divider { anchors.bottom: parent.bottom }
        }

        Item {
            id: body
            Layout.fillWidth: true
            Layout.fillHeight: true
            readonly property bool vertical: view.code.vertical
            readonly property real handleSize: Theme.space.s
            readonly property real length: vertical ? height : width
            // the room of the source, in whole pixels
            readonly property real first: !view.split ? length
                : Math.round(Math.max(Theme.size.toolMinimum, Math.min(length - handleSize - Theme.size.toolMinimum,
                                                                         (length - handleSize) * view.code.split)))

            Loader {
                id: source
                objectName: "sourceLoader"
                active: view.showsSource
                focus: view.showsSource
                x: 0
                y: 0
                width: body.vertical || !view.split ? body.width : body.first
                height: !body.vertical || !view.split ? body.height : body.first
                sourceComponent: SourcePane { app: view.app; focus: true }
            }
            Item {
                id: handle
                objectName: "codeSplitHandle"
                visible: view.split
                x: body.vertical ? 0 : body.first
                y: body.vertical ? body.first : 0
                width: body.vertical ? body.width : body.handleSize
                height: body.vertical ? body.handleSize : body.height
                Rectangle {
                    anchors.centerIn: parent
                    width: body.vertical ? Theme.size.paneGripHeight : Theme.size.paneGripWidth
                    height: body.vertical ? Theme.size.paneGripWidth : Theme.size.paneGripHeight
                    radius: Math.min(width, height) / 2
                    color: grab.pressed ? Theme.colors.accent : grab.containsMouse ? Theme.colors.text_muted : Theme.colors.control_border
                    Behavior on color { ColorFade {} }
                }
                MouseArea {
                    id: grab
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: body.vertical ? Qt.SplitVCursor : Qt.SplitHCursor
                    onPositionChanged: mouse => {
                        if (!pressed || body.length <= body.handleSize) return
                        const p = mapToItem(body, mouse.x, mouse.y)
                        view.code.setSplit(((body.vertical ? p.y : p.x) - body.handleSize / 2) / (body.length - body.handleSize))
                    }
                }
            }
            Loader {
                id: rendered
                objectName: "renderedLoader"
                active: view.showsRendered
                x: view.split && !body.vertical ? body.first + body.handleSize : 0
                y: view.split && body.vertical ? body.first + body.handleSize : 0
                width: body.width - x
                height: body.height - y
                sourceComponent: RenderedPane { code: view.code }
            }
        }
    }
}

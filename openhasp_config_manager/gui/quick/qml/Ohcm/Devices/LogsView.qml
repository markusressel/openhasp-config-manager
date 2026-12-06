// The Logs view (`app.logs`): the log of the plate of the active tab, a line per row (`logs.lines`: the time and
// memory muted, the tag bold, the message in the color of its level), the state of the connection as a pill, a filter,
// and a note while the plate sends no colors. It follows the newest line unless it was scrolled up (then a button
// follows it again); *Follow* and *Clear* are buttons in the header of the view. Lines are selected with a click,
// Shift+click and the arrows (with Shift to extend), and copied with Ctrl+C (Edit > Copy) or the context menu (right
// button, Menu key, Shift+F10), which also copies every line.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls
import Ohcm.Window

PartScope {
    id: view
    readonly property QtObject logs: app.logs

    // the font of the lines, where the columns of the log line up
    readonly property string logFont: Theme.codeFont

    part: "logs"

    // the color of the message of a line of a level ("" for none)
    function levelColor(level) {
        switch (level) {
        case "error": return Theme.colors.error
        case "warning": return Theme.colors.warning
        case "trace": return Theme.colors.text_muted
        case "verbose": return Theme.colors.log_verbose
        case "debug": return Theme.colors.log_debug
        case "sent": return Theme.colors.success
        case "received": return Theme.colors.log_received
        default: return Theme.colors.text
        }
    }

    ColumnLayout {
        anchors { fill: parent; margins: Theme.space.s }
        spacing: Theme.space.xs

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.space.s
            Pill {
                objectName: "logLink"
                hoverEnabled: true
                text: view.logs.link.label
                tone: view.logs.link.tone
                ToolTip.visible: hovered
                ToolTip.delay: Theme.tipDelay
                ToolTip.text: view.logs.link.text
            }
            Item { Layout.fillWidth: true }
            TextField {
                objectName: "logFilter"
                Layout.preferredWidth: Theme.size.sliderLength
                placeholderText: "Filter…"
                text: view.logs.filter
                onTextEdited: view.logs.setFilter(text)
                Keys.onEscapePressed: event => {
                    if (text !== "") {
                        clear()
                        view.logs.setFilter("")
                    } else {
                        event.accepted = false
                    }
                }
                ToolTip.visible: hovered
                ToolTip.delay: Theme.tipDelay
                ToolTip.text: "Only the lines that contain this text (ignoring case)"
            }
        }

        // while the plate sends no colors, the levels are only guessed
        Reveal {
            Layout.fillWidth: true
            shown: view.logs.colorsMissing
            Banner {
                objectName: "logColorsMissing"
                tone: "neutral"
                text: "The plate sends no colors, so errors and warnings are only guessed from the text."
                Button {
                    objectName: "enableLogColors"
                    text: "Enable colors…"
                    icon.source: "image://icon/palette"
                    onClicked: view.logs.enableColors()
                    ToolTip.visible: hovered
                    ToolTip.delay: Theme.tipDelay
                    ToolTip.text: "Ask the plate to send the level of each line (debug.ansi)"
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: Theme.colors.sunken
            radius: Theme.radius.small
            border.width: list.activeFocus && list.focusReason !== Qt.MouseFocusReason ? Theme.focusWidth : 0
            border.color: Theme.colors.focus

            ListView {
                id: list
                objectName: "logLines"
                // true while the view moves itself to the end: that is not the user scrolling away from it
                property bool pinning: false

                anchors { fill: parent; margins: Theme.space.xs }
                clip: true
                activeFocusOnTab: true
                keyNavigationEnabled: false
                currentIndex: -1
                model: view.logs.lines
                boundsBehavior: Flickable.StopAtBounds
                reuseItems: true
                ScrollBar.vertical: ScrollBar {}

                function toEnd() {
                    pinning = true
                    positionViewAtEnd()
                    pinning = false
                }
                onHeightChanged: if (view.logs.isFollowing) Qt.callLater(toEnd)
                onContentYChanged: if (!pinning && (moving || dragging || verticalScrollBar.pressed)) view.logs.scrolled(atYEnd)
                onMovementEnded: view.logs.scrolled(atYEnd)
                readonly property ScrollBar verticalScrollBar: ScrollBar.vertical

                // the last row in view, where the selection starts from the keyboard
                function lastShown() {
                    const row = indexAt(0, contentY + height - 1)
                    return row < 0 ? count - 1 : row
                }
                // the selection moved by the keyboard: its line comes into view, which may leave the end
                function keepInView() {
                    const row = view.logs.lines.currentRow
                    if (row < 0)
                        return
                    positionViewAtIndex(row, ListView.Contain)
                    view.logs.scrolled(atYEnd)
                }
                function moveSelection(delta, extend) {
                    view.logs.lines.move_selection(delta, extend, lastShown())
                    keepInView()
                }

                Keys.onPressed: event => {
                    const extend = (event.modifiers & Qt.ShiftModifier) !== 0
                    if (event.key === Qt.Key_Up)
                        moveSelection(-1, extend)
                    else if (event.key === Qt.Key_Down)
                        moveSelection(1, extend)
                    else if (event.key === Qt.Key_PageUp)
                        moveSelection(-Math.max(1, Math.floor(height / Theme.controlHeight)), extend)
                    else if (event.key === Qt.Key_PageDown)
                        moveSelection(Math.max(1, Math.floor(height / Theme.controlHeight)), extend)
                    else if (event.key === Qt.Key_Home)
                        moveSelection(-count, extend)
                    else if (event.key === Qt.Key_End)
                        moveSelection(count, extend)
                    else if (event.key === Qt.Key_Escape && view.logs.lines.hasSelection)
                        view.logs.lines.clear_selection()
                    else if (event.key === Qt.Key_Menu || (event.key === Qt.Key_F10 && extend))
                        lineMenu.popup(list, 0, Math.round(list.height / 2))
                    else
                        return
                    event.accepted = true
                }

                // a click selects a line, Shift+click up to it; the right button opens the menu (on the selection).
                // The handler lives in the content item of the list (as everything declared in a Flickable), so its
                // positions move with the content: the point is taken from the scene, for the content (`indexAt`) and
                // for the list (the menu).
                TapHandler {
                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                    onTapped: (eventPoint, button) => {
                        list.forceActiveFocus(Qt.MouseFocusReason)
                        const inContent = list.contentItem.mapFromItem(null, eventPoint.scenePosition)
                        const row = list.indexAt(inContent.x, inContent.y)
                        const shift = (point.modifiers & Qt.ShiftModifier) !== 0
                        if (button === Qt.RightButton) {
                            if (row >= 0 && !list.itemAtIndex(row).selected)
                                view.logs.lines.select(row, false)
                            const inList = list.mapFromItem(null, eventPoint.scenePosition)
                            lineMenu.popup(list, Math.round(inList.x), Math.round(inList.y))
                        } else if (row >= 0) {
                            view.logs.lines.select(row, shift)
                        } else {
                            view.logs.lines.clear_selection()
                        }
                    }
                }

                // the time and tag, then the message: next to them with its lines under each other, or under them while
                // the view is too narrow for that
                delegate: Item {
                    id: line
                    required property string prefix
                    required property string tag
                    required property string message
                    required property string level
                    required property bool selected
                    readonly property bool narrow: width - head.width < 2 * Theme.size.toolMinimum
                    width: ListView.view.width
                    implicitHeight: narrow ? head.height + body.height : Math.max(head.height, body.height)
                    height: implicitHeight
                    Rectangle {
                        anchors.fill: parent
                        visible: line.selected
                        color: Theme.colors.accent_tint
                    }
                    Row {
                        id: head
                        Text {
                            text: line.prefix
                            font.family: view.logFont
                            font.pointSize: Theme.fontSize.caption
                            color: Theme.colors.text_muted
                        }
                        Text {
                            text: line.tag
                            font.family: view.logFont
                            font.pointSize: Theme.fontSize.caption
                            font.bold: true
                            color: Theme.colors.text
                        }
                    }
                    Text {
                        id: body
                        objectName: "logMessage"
                        x: line.narrow ? Theme.space.l : Math.ceil(head.width)
                        y: line.narrow ? head.height : 0
                        width: line.width - x
                        text: line.message
                        font.family: view.logFont
                        font.pointSize: Theme.fontSize.caption
                        wrapMode: Text.WrapAnywhere
                        color: view.levelColor(line.level)
                    }
                }

                // nothing to show: why
                Label {
                    objectName: "logEmpty"
                    visible: list.count === 0
                    anchors.centerIn: parent
                    width: Math.min(Math.ceil(implicitWidth), list.width - 2 * Theme.space.m)
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                    text: view.logs.filter !== "" ? "No line contains “" + view.logs.filter + "”." : view.logs.link.text
                    color: Theme.colors.text_muted
                }
            }

            // scrolled up: follow the newest line again
            Button {
                objectName: "logFollow"
                anchors { right: parent.right; bottom: parent.bottom; margins: Theme.space.m }
                opacity: view.logs.isFollowing ? 0 : 1
                visible: opacity > 0
                Behavior on opacity { NumberFade {} }
                text: "Follow"
                icon.source: "image://icon/arrow-collapse-down"
                onClicked: view.logs.scrolled(true)
                ToolTip.visible: hovered
                ToolTip.delay: Theme.tipDelay
                ToolTip.text: "Scroll to the newest line and follow the log again"
            }
        }
    }

    Menu {
        id: lineMenu
        objectName: "logMenu"
        // the keyboard goes on in the lines
        onClosed: list.forceActiveFocus()
        MenuItem {
            objectName: "logMenu_copy"
            text: "Copy"
            icon.source: "image://icon/content-copy"
            shortcutText: "Ctrl+C"
            enabled: view.logs.lines.hasSelection
            onTriggered: view.logs.copySelection()
        }
        MenuItem {
            objectName: "logMenu_copyAll"
            text: "Copy all"
            icon.source: "image://icon/content-copy"
            enabled: list.count > 0
            onTriggered: view.logs.copyAll()
        }
    }

    Connections {
        target: view.logs
        function onFollowRequested() { Qt.callLater(list.toEnd) }
    }
    // new lines: at capacity the oldest go as many as come, so the count of the list stays and can't tell
    Connections {
        target: view.logs.lines
        function onRowsInserted() { if (view.logs.isFollowing) Qt.callLater(list.toEnd) }
        function onModelReset() { if (view.logs.isFollowing) Qt.callLater(list.toEnd) }
    }
}

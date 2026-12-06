// The editor of one open file (`FileEditor` of gui/quick/code/file_editor.py): a TextEdit in a Flickable that shows the
// projection of the file (folds replaced by placeholders), the gutter with line numbers, problems, color swatches and fold
// markers, the marks on the text (the line of the cursor, brackets, search matches, problems, a flash, values of templates),
// the card of the hover and the completion list. Python decides all of it; this draws what `editor` says, in the
// coordinates of the text, and hands the keys and the mouse to it.
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

FocusScope {
    id: view
    required property QtObject app
    required property QtObject editor
    readonly property QtObject code: app.code
    readonly property alias edit: edit
    readonly property alias flick: flick
    readonly property real lineHeight: metrics.height

    objectName: "fileEditor"
    clip: true

    function focusText() {
        edit.forceActiveFocus()
    }

    function applyTheme() {
        editor.setTheme(Theme.dark, Theme.colors.border, Theme.colors.text_muted, Theme.colors.text)
    }
    Connections {
        target: Theme
        function onColorsChanged() { view.applyTheme() }
    }
    Component.onCompleted: {
        applyTheme()
        editor.attach(edit, flick)
    }
    Component.onDestruction: if (editor) editor.detach()

    FontMetrics {
        id: metrics
        font: edit.font
    }

    Rectangle {
        anchors.fill: parent
        color: Theme.colors.sunken
    }

    // --- the gutter ---
    Rectangle {
        id: gutter
        objectName: "gutter"
        readonly property int digits: Math.max(2, String(view.editor.lineCount).length)
        readonly property int numberWidth: Math.ceil(metrics.advanceWidth("9") * digits)
        readonly property int markerWidth: Math.max(Math.ceil(metrics.height), Theme.iconSize.medium)
        width: Theme.space.xs + markerWidth + Theme.space.xs + numberWidth + Theme.space.s + markerWidth
        height: parent.height
        color: Theme.colors.surface
        clip: true

        Repeater {
            model: view.editor.gutter
            Item {
                id: row
                required property var modelData
                objectName: "gutterLine_" + modelData.line
                y: Math.round(modelData.y - flick.contentY)
                width: gutter.width
                height: modelData.height

                Dot {
                    objectName: "gutterMarker_" + row.modelData.line
                    visible: row.modelData.severity !== ""
                    x: Theme.space.xs
                    anchors.verticalCenter: parent.verticalCenter
                    size: Theme.dot.small
                    hue: row.modelData.severity === "error" ? Theme.colors.error : Theme.colors.warning
                }
                Row {
                    objectName: "gutterSwatch_" + row.modelData.line
                    visible: row.modelData.swatch.length > 0
                    x: Theme.space.xs + Theme.dot.small + Theme.space.xxs
                    anchors.verticalCenter: parent.verticalCenter
                    Repeater {
                        model: row.modelData.swatch
                        Rectangle {
                            required property var modelData
                            width: Math.max(Math.floor(Theme.dot.medium / row.modelData.swatch.length), 2)
                            height: Theme.dot.medium
                            color: modelData
                        }
                    }
                }
                Text {
                    x: Theme.space.xs + gutter.markerWidth + Theme.space.xs
                    width: gutter.numberWidth
                    height: parent.height
                    horizontalAlignment: Text.AlignRight
                    verticalAlignment: Text.AlignVCenter
                    text: row.modelData.line
                    font: edit.font
                    color: row.modelData.current ? Theme.colors.text : Theme.colors.text_muted
                }
                // the fold marker: a chevron like those of the Files tree, down while the object is open
                Item {
                    id: marker
                    objectName: "foldMarker_" + row.modelData.line
                    visible: row.modelData.fold !== ""
                    x: gutter.width - gutter.markerWidth
                    width: gutter.markerWidth
                    height: parent.height
                    Icon {
                        x: Math.round((parent.width - width) / 2)
                        y: Math.round((parent.height - height) / 2)
                        size: Theme.iconSize.medium
                        name: "chevron-right"
                        rotation: row.modelData.fold === "folded" ? 0 : 90
                        color: row.modelData.fold === "folded" ? Theme.colors.accent
                             : foldArea.containsMouse ? Theme.colors.text : Theme.colors.text_muted
                    }
                }
                // a click anywhere on the row of a foldable line folds or unfolds it, not only on the marker
                MouseArea {
                    id: foldArea
                    objectName: "foldRow_" + row.modelData.line
                    anchors.fill: parent
                    enabled: row.modelData.fold !== ""
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: view.editor.toggleFold(row.modelData.line)
                }
            }
        }
    }

    // --- the text ---
    Flickable {
        id: flick
        objectName: "editorFlick"
        anchors { fill: parent; leftMargin: gutter.width + Theme.space.xs }
        // room after the text only while it doesn't fit: a text that fits doesn't scroll. Below the text also the bar
        // at the bottom, so it never covers the last line.
        readonly property real textHeight: edit.contentHeight + (edit.contentWidth > width ? hbar.height : 0)
        contentWidth: edit.contentWidth > width ? edit.contentWidth + Theme.space.xl : width
        contentHeight: textHeight > height ? textHeight + Theme.space.xl : height
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        interactive: false
        ScrollBar.vertical: ScrollBar { }
        ScrollBar.horizontal: ScrollBar { id: hbar }

        // under the text: the line of the cursor, brackets, matches, a flash
        Repeater {
            model: view.editor.cursorMarks
            Rectangle {
                required property var modelData
                objectName: "mark_" + modelData.kind
                z: -1
                x: modelData.x
                y: modelData.y
                width: modelData.kind === "line" ? flick.contentWidth : modelData.width
                height: modelData.height
                color: modelData.kind === "line" ? Theme.tint(Theme.colors.accent, Theme.layer.hover)
                                                 : Theme.tint(Theme.colors.accent, Theme.wash.press)
            }
        }
        Repeater {
            model: view.editor.marks
            Item {
                id: mark
                required property var modelData
                objectName: "mark_" + modelData.kind
                readonly property bool under: modelData.kind === "match" || modelData.kind === "flash"
                z: under ? -1 : 1
                x: modelData.x
                y: modelData.y
                width: modelData.kind === "flash" ? flick.contentWidth : modelData.width
                height: modelData.height
                Rectangle {
                    visible: mark.under
                    anchors.fill: parent
                    color: mark.modelData.kind === "match" ? Theme.tint(Theme.colors.warning, Theme.wash.hover)
                                                           : Theme.tint(Theme.colors.accent, Theme.wash.hover)
                }
                Rectangle {
                    visible: mark.modelData.kind === "error" || mark.modelData.kind === "warning" || mark.modelData.kind === "link"
                    width: parent.width
                    height: Theme.focusWidth
                    anchors.bottom: parent.bottom
                    color: mark.modelData.kind === "error" ? Theme.colors.error
                         : mark.modelData.kind === "warning" ? Theme.colors.warning : Theme.colors.accent
                }
                Label {
                    visible: mark.modelData.kind === "values"
                    x: Theme.space.l
                    height: parent.height
                    verticalAlignment: Text.AlignVCenter
                    text: mark.modelData.text
                    font.family: edit.font.family
                    font.pointSize: edit.font.pointSize
                    font.italic: true
                    color: Theme.colors.text_muted
                    background: Rectangle { color: Theme.colors.sunken }
                }
            }
        }

        TextEdit {
            id: edit
            objectName: "textEdit"
            // not its implicitWidth without wrapping: that lays out the whole text at every change (the text draws past the width,
            // `contentWidth` says how far)
            width: view.code.wordWrap ? flick.width - Theme.space.s : flick.width
            textFormat: TextEdit.PlainText
            wrapMode: view.code.wordWrap ? TextEdit.Wrap : TextEdit.NoWrap
            color: Theme.colors.text
            selectionColor: Theme.colors.accent_tint
            selectedTextColor: Theme.colors.text
            selectByMouse: true
            persistentSelection: true
            focus: true
            font.family: view.code.fontFamily
            font.pointSize: view.code.fontSize
            tabStopDistance: metrics.advanceWidth(" ") * 2

            // the keys of the window this editor uses itself (see "Keys" in the contracts of docs/qt-quick-migration.md)
            Keys.onShortcutOverride: event => {
                const control = (event.modifiers & Qt.ControlModifier) !== 0
                event.accepted = event.key === Qt.Key_Delete
                    || (control && [Qt.Key_S, Qt.Key_Minus, Qt.Key_Equal, Qt.Key_Plus, Qt.Key_Underscore,
                                    Qt.Key_Slash, Qt.Key_F, Qt.Key_Space].indexOf(event.key) >= 0)
                    || (view.editor.completion.shown && [Qt.Key_Escape, Qt.Key_Up, Qt.Key_Down, Qt.Key_Return,
                                                         Qt.Key_Enter, Qt.Key_Tab, Qt.Key_Backtab].indexOf(event.key) >= 0)
            }
            Keys.onPressed: event => {
                if (view.editor.key(event.key, event.modifiers, event.text)) {
                    event.accepted = true
                    return
                }
                const typed = event.text
                if (event.key === Qt.Key_Escape && view.code.find.open) {
                    view.code.closeFind()
                    event.accepted = true
                    return
                }
                const key = event.key
                Qt.callLater(() => { if (view.editor) view.editor.typed(typed, key) })
            }
            Keys.onReleased: event => { if (event.key === Qt.Key_Control) view.editor.controlReleased() }
            onCursorRectangleChanged: Qt.callLater(() => { if (view.editor) view.editor.ensure_cursor_visible() })

            HoverHandler {
                id: hover
                cursorShape: view.editor.overLink ? Qt.PointingHandCursor : Qt.IBeamCursor
                onPointChanged: if (hovered) view.editor.mouseMoved(point.position.x, point.position.y,
                                                                   (point.modifiers & Qt.ControlModifier) !== 0)
                onHoveredChanged: if (!hovered) view.editor.mouseLeft()
            }
            TapHandler {
                // passive: the TextEdit still places the cursor
                grabPermissions: PointerHandler.TakeOverForbidden
                gesturePolicy: TapHandler.DragThreshold
                onPressedChanged: if (pressed) view.editor.mousePressed()
            }
            TapHandler {
                // a click on the placeholder of a fold unfolds it
                acceptedModifiers: Qt.NoModifier
                grabPermissions: PointerHandler.TakeOverForbidden
                gesturePolicy: TapHandler.DragThreshold
                onTapped: point => view.editor.clicked(point.position.x, point.position.y)
            }
            TapHandler {
                acceptedModifiers: Qt.ControlModifier
                grabPermissions: PointerHandler.TakeOverForbidden
                onTapped: (point, button) => view.editor.ctrlClicked(point.position.x, point.position.y)
            }
            TapHandler {
                acceptedButtons: Qt.RightButton
                onTapped: point => {
                    contextMenuLoader.active = true
                    const menu = contextMenuLoader.item
                    menu.offers = view.editor.menuAt(point.position.x, point.position.y)
                    menu.popup(edit, point.position.x, point.position.y)
                }
            }

            // Dragging the selection moves it (a copy with Ctrl held at the drop), as in the widget editor: the TextEdit
            // can't, it starts a new selection. A press anywhere else goes on to the TextEdit.
            MouseArea {
                id: textDrag
                objectName: "textDrag"
                anchors.fill: parent
                property bool dragging: false
                property point start
                property rect caret
                // whether the mouse is over the text that shows: a drop elsewhere (the gutter, another view, outside the
                // window) moves nothing, as a drop of the widget editor onto no target
                property bool overText: false
                function shows(mouse) {
                    const at = mapToItem(flick, mouse.x, mouse.y)
                    return at.x >= 0 && at.y >= 0 && at.x < flick.width && at.y < flick.height
                }
                cursorShape: dragging ? (overText ? Qt.DragMoveCursor : Qt.ForbiddenCursor) : view.editor.overLink ? Qt.PointingHandCursor : Qt.IBeamCursor
                onPressed: mouse => {
                    mouse.accepted = mouse.button === Qt.LeftButton
                        && (mouse.modifiers & ~Qt.ControlModifier) === 0
                        && view.editor.overSelection(mouse.x, mouse.y)
                    if (!mouse.accepted)
                        return
                    view.editor.mousePressed()
                    start = Qt.point(mouse.x, mouse.y)
                    dragging = false
                }
                onPositionChanged: mouse => {
                    if (!dragging && Math.hypot(mouse.x - start.x, mouse.y - start.y) < Application.styleHints.startDragDistance)
                        return
                    dragging = true
                    overText = shows(mouse)
                    caret = view.editor.dropCaret(mouse.x, mouse.y)
                }
                onReleased: mouse => {
                    if (dragging) {
                        if (shows(mouse))
                            view.editor.dropSelection(mouse.x, mouse.y, (mouse.modifiers & Qt.ControlModifier) !== 0)
                    } else if (mouse.modifiers & Qt.ControlModifier)
                        view.editor.ctrlClicked(mouse.x, mouse.y)
                    else
                        view.editor.placeCursor(mouse.x, mouse.y)
                    dragging = false
                }
                onCanceled: dragging = false
                Rectangle {
                    objectName: "dropCaret"
                    visible: textDrag.dragging && textDrag.overText
                    x: textDrag.caret.x
                    y: textDrag.caret.y
                    width: Math.max(2, textDrag.caret.width)
                    height: textDrag.caret.height
                    color: Theme.colors.accent
                }
            }
        }

        // the color string the color picker changes (Ctrl+click): the picker opens at it; the focus it gets back goes to the text
        Item {
            id: colorAnchor
            objectName: "colorAnchor"
            x: view.editor.colorEdit.x
            y: view.editor.colorEdit.y
            width: view.editor.colorEdit.width
            height: view.editor.colorEdit.height
            onActiveFocusChanged: if (activeFocus) edit.forceActiveFocus()
        }

        WheelHandler {
            acceptedModifiers: Qt.ControlModifier
            onWheel: event => view.code.zoom(event.angleDelta.y > 0 ? 1 : -1)
        }
        WheelHandler {
            acceptedModifiers: Qt.NoModifier
            orientation: Qt.Vertical
            onWheel: event => flick.contentY = Math.round(Math.max(0, Math.min(flick.contentHeight - flick.height,
                                                          flick.contentY - event.angleDelta.y / 120 * 3 * view.lineHeight)))
        }
        WheelHandler {
            acceptedModifiers: Qt.ShiftModifier
            onWheel: event => flick.contentX = Math.round(Math.max(0, Math.min(flick.contentWidth - flick.width,
                                                          flick.contentX - event.angleDelta.y / 120 * 3 * view.lineHeight)))
        }
    }

    CompletionList {
        app: view.app
        editor: view.editor
        textItem: edit
    }
    HoverCard {
        editor: view.editor
        textItem: edit
        area: view
    }

    // made when it first opens
    Loader {
        id: colorPicker
        active: false
        sourceComponent: ColorPicker {
            anchor: colorAnchor
            colors: view.code.colors
            value: view.editor.colorEdit.text
            onPicked: text => view.editor.pickColor(text)
            onClosed: view.editor.endColorEdit()
        }
    }
    Connections {
        target: view.editor
        function onColorPickerRequested() {
            colorPicker.active = true
            colorPicker.item.open()
        }
        function onColorEditChanged() {
            if (!view.editor.colorEdit.shown && colorPicker.item && colorPicker.item.visible) colorPicker.item.close()
        }
    }

    // made when it first opens
    Loader {
        id: contextMenuLoader
        active: false
        sourceComponent: Component {
            Menu {
                id: contextMenu
                objectName: "editorMenu"
                // what the menu offers where it was opened (`FileEditor.menuAt`)
                property var offers: ({canUndo: false, canRedo: false, color: false, x: 0, y: 0})
                MenuItem { text: "Undo\tCtrl+Z"; enabled: contextMenu.offers.canUndo; onTriggered: view.editor.undo() }
                MenuItem { text: "Redo\tCtrl+Shift+Z"; enabled: contextMenu.offers.canRedo; onTriggered: view.editor.redo() }
                MenuSeparator { }
                MenuItem { text: "Cut\tCtrl+X"; onTriggered: view.editor.cut() }
                MenuItem { text: "Copy\tCtrl+C"; onTriggered: view.editor.copy() }
                MenuItem { text: "Paste\tCtrl+V"; onTriggered: view.editor.paste() }
                MenuItem { text: "Select all\tCtrl+A"; onTriggered: edit.selectAll() }
                MenuSeparator { }
                MenuItem {
                    objectName: "editPartItem"
                    text: "Edit the part"
                    visible: contextMenu.visible && view.code.currentIsPart()
                    height: visible ? implicitHeight : 0
                    onTriggered: view.code.editPart()
                }
                MenuItem {
                    objectName: "editColorItem"
                    text: "Edit color…\tCtrl+click"
                    visible: contextMenu.offers.color
                    height: visible ? implicitHeight : 0
                    onTriggered: view.editor.editColorAt(contextMenu.offers.x, contextMenu.offers.y)
                }
                MenuItem { text: "Format document\tCtrl+Alt+L"; enabled: view.editor.editable; onTriggered: view.editor.formatDocument() }
                MenuItem { text: "Rename id…\tShift+F6"; enabled: view.editor.editable; onTriggered: view.code.renameCurrent() }
                MenuItem { text: "Fold\tCtrl+-"; enabled: view.editor.editable; onTriggered: view.editor.foldAtCursor() }
                MenuItem { text: "Unfold\tCtrl+="; enabled: view.editor.editable; onTriggered: view.editor.unfoldAtCursor() }
                MenuItem { text: "Fold all"; enabled: view.editor.editable; onTriggered: view.editor.foldAll() }
                MenuItem { text: "Unfold all"; enabled: view.editor.editable; onTriggered: view.editor.unfoldAll() }
                // the focus goes back to the text, unless an entry opened the color picker
                onClosed: if (!colorPicker.item || !colorPicker.item.visible) edit.forceActiveFocus()
            }
        }
    }
}

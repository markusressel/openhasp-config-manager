// The field of a template (or of a value of the `!include`): it shows its row's text, says what is typed (`edited`,
// with the cursor), and suggests the variables the template can use while it is typed (with `suggesting`): best match
// first, the matched characters marked (`inspector.suggest`). Up and Down move in the list, Enter and Tab write the
// variable at the cursor (`inspector.complete`), Esc closes the list, a second Esc forgets what was typed (`reverted`).
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

TextField {
    id: edit
    required property string rowKey
    required property var row
    required property QtObject inspector
    // "" for a property, `vars` or `for` for a value of the `!include`
    property string section: ""
    property bool suggesting: true
    property string value: row.text
    signal edited(string text, int cursor)
    signal reverted()

    problem: row.error !== ""
    placeholderText: row.placeholder
    ToolTip.visible: hovered && row.tip !== "" && !(suggestions.item && suggestions.item.opened)
    ToolTip.text: row.tip
    ToolTip.delay: Theme.tipDelay

    onValueChanged: if (text !== value) text = value
    Component.onCompleted: {
        text = value
        // the start of a long template is what tells it apart
        cursorPosition = 0
        const cursor = inspector.takeFocus(rowKey)
        if (cursor >= 0) Qt.callLater(() => { edit.forceActiveFocus(); edit.cursorPosition = cursor })
    }
    onTextEdited: {
        edited(text, cursorPosition)
        if (suggesting) {
            suggestions.active = true
            suggestions.item.typed(text, cursorPosition)
        }
    }
    onActiveFocusChanged: if (!activeFocus && suggestions.item) suggestions.item.close()

    Keys.onPressed: event => {
        const list = suggestions.item
        if (list && list.opened && list.handleKey(event)) { event.accepted = true; return }
        if (event.key === Qt.Key_Escape && (text !== value || problem)) {
            text = value
            reverted()
            event.accepted = true
        }
    }

    // the list of suggestions, made when something is first typed
    Loader {
        id: suggestions
        active: false
        sourceComponent: suggestionList
    }
    Component {
        id: suggestionList
        Popup {
            id: list
            objectName: "suggestions"
            property var rows: []
            parent: edit
            // where the field is in the window, taken when the list opens: the list stays inside the window
            property point at: Qt.point(0, 0)
            readonly property real room: stage ? stage.width - at.x - Theme.space.s : width
            readonly property Item stage: Overlay.overlay
            onAboutToShow: at = edit.mapToItem(stage, 0, 0)
            y: edit.height + Theme.space.xxs
            width: Math.round(Math.max(edit.width, Math.min(Theme.size.dialogWidth - 2 * Theme.space.l,
                                                            (stage ? stage.width : 0) - 2 * Theme.space.s)))
            x: Math.round(Math.min(0, room - width))
            height: Math.min(view.contentHeight, 8 * Theme.controlHeight) + topPadding + bottomPadding
            padding: Theme.space.xxs
            focus: false
            closePolicy: Popup.CloseOnPressOutsideParent

            function typed(text, cursor) {
                rows = edit.inspector.suggest(edit.section, text, cursor).rows
                view.currentIndex = rows.length > 0 ? 0 : -1
                if (rows.length === 0) close()
                else if (!opened && edit.activeFocus) open()
            }

            function pick(index) {
                if (index < 0 || index >= rows.length) return false
                const done = edit.inspector.complete(edit.text, edit.cursorPosition, rows[index].template)
                close()
                edit.text = done.text
                edit.cursorPosition = done.cursor
                edit.edited(edit.text, edit.cursorPosition)
                return true
            }

            function move(step) {
                view.currentIndex = Math.max(0, Math.min(rows.length - 1, view.currentIndex + step))
                view.positionViewAtIndex(view.currentIndex, ListView.Contain)
            }

            // whether the key was taken: the field doesn't see it then
            function handleKey(event) {
                switch (event.key) {
                case Qt.Key_Down: move(1); return true
                case Qt.Key_Up: move(-1); return true
                case Qt.Key_PageDown: move(7); return true
                case Qt.Key_PageUp: move(-7); return true
                case Qt.Key_Escape: close(); return true
                case Qt.Key_Return:
                case Qt.Key_Enter:
                case Qt.Key_Tab:
                    return pick(view.currentIndex)
                }
                return false
            }

            contentItem: ListView {
                id: view
                clip: true
                implicitHeight: contentHeight
                model: list.rows
                highlightMoveDuration: 0
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { }
                delegate: ItemDelegate {
                    id: suggestion
                    required property var modelData
                    required property int index
                    objectName: "suggestion_" + modelData.template
                    width: ListView.view.width
                    focusPolicy: Qt.NoFocus
                    highlighted: ListView.isCurrentItem
                    padding: Theme.space.xs
                    contentItem: Row {
                        spacing: Theme.space.m
                        Row {
                            Repeater {
                                model: suggestion.modelData.parts
                                Label {
                                    required property var modelData
                                    text: modelData.text
                                    textFormat: Text.PlainText
                                    font.family: Theme.codeFont
                                    font.bold: modelData.matched
                                    color: modelData.matched ? Theme.colors.warning : Theme.colors.text
                                }
                            }
                        }
                        Label {
                            // the value as it is written, also when it looks like markup
                            text: "= " + suggestion.modelData.value
                            textFormat: Text.PlainText
                            color: Theme.colors.text_muted
                            elide: Text.ElideRight
                        }
                    }
                    onHoveredChanged: if (hovered) ListView.view.currentIndex = index
                    onClicked: list.pick(index)
                }
            }
        }
    }
}

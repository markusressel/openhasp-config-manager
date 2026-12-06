// Search and replace in the file of the current tab (`app.code.find`; Ctrl+F opens it, Esc closes it): the matches are
// marked in the text, Enter goes to the next one, Shift+Enter to the one before.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Rectangle {
    id: bar
    required property QtObject code
    readonly property var find: code.find

    objectName: "findBar"
    implicitHeight: column.implicitHeight + 2 * Theme.space.xs
    color: Theme.colors.surface

    function search() {
        code.setFind(findField.text, caseButton.checked, wordButton.checked, regexButton.checked)
    }
    function focusField() {
        findField.forceActiveFocus()
        findField.selectAll()
    }
    Connections {
        target: bar.code
        function onFindFocusRequested() { bar.focusField() }
    }

    ColumnLayout {
        id: column
        anchors { fill: parent; margins: Theme.space.xs; leftMargin: Theme.space.s; rightMargin: Theme.space.s }
        spacing: Theme.space.xs

        RowLayout {
            spacing: Theme.space.xs
            TextField {
                id: findField
                objectName: "findField"
                Layout.fillWidth: true
                placeholderText: "Find"
                text: bar.find.text
                problem: bar.find.invalid
                onTextEdited: bar.search()
                Keys.onReturnPressed: event => bar.code.findStep((event.modifiers & Qt.ShiftModifier) === 0)
                Keys.onEnterPressed: event => bar.code.findStep((event.modifiers & Qt.ShiftModifier) === 0)
                Keys.onEscapePressed: bar.code.closeFind()
            }
            IconButton {
                id: caseButton
                objectName: "findCase"
                iconName: "format-letter-case"
                tip: "Match case"
                checkable: true
                checked: bar.find.caseSensitive
                onToggled: bar.search()
            }
            IconButton {
                id: wordButton
                objectName: "findWord"
                iconName: "format-letter-matches"
                tip: "Whole words"
                checkable: true
                checked: bar.find.wholeWord
                onToggled: bar.search()
            }
            IconButton {
                id: regexButton
                objectName: "findRegex"
                iconName: "regex"
                tip: "Regular expression"
                checkable: true
                checked: bar.find.regex
                onToggled: bar.search()
            }
            Label {
                objectName: "findStatus"
                text: bar.find.status
                color: bar.find.invalid ? Theme.colors.error : Theme.colors.text_muted
            }
            IconButton {
                objectName: "findPrevious"
                iconName: "chevron-up"
                tip: "Previous match (Shift+Enter)"
                onClicked: bar.code.findStep(false)
            }
            IconButton {
                objectName: "findNext"
                iconName: "chevron-down"
                tip: "Next match (Enter)"
                onClicked: bar.code.findStep(true)
            }
            IconButton {
                objectName: "findClose"
                iconName: "close"
                tip: "Close (Esc)"
                onClicked: bar.code.closeFind()
            }
        }
        RowLayout {
            spacing: Theme.space.xs
            TextField {
                id: replaceField
                objectName: "replaceField"
                Layout.fillWidth: true
                placeholderText: "Replace"
                Keys.onReturnPressed: bar.code.replaceOne(text)
                Keys.onEnterPressed: bar.code.replaceOne(text)
                Keys.onEscapePressed: bar.code.closeFind()
            }
            Button {
                objectName: "replaceOne"
                text: "Replace"
                onClicked: bar.code.replaceOne(replaceField.text)
            }
            Button {
                objectName: "replaceAll"
                text: "Replace all"
                onClicked: bar.code.replaceAll(replaceField.text)
            }
        }
    }
}

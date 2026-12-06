// The field of a property, by the kind its row says (`row.field`): a text, a number, a switch, a list of the values it
// takes, a color (with a swatch that opens the picker), or a template (with the variables it can use). An edit goes to
// the inspector as it is typed; it applies it if it is valid, else the row says what is wrong. Esc forgets what was typed
// and not applied. A field shows a new value of its row (an undo, a move in the preview) also while it has the focus.
// The pickers are made when they first open: an object has many fields, and most of them are never picked for.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Item {
    id: field
    required property string rowKey
    required property var row
    required property QtObject inspector

    implicitHeight: Theme.controlHeight

    Loader {
        id: loader
        width: field.width
        sourceComponent: {
            switch (field.row.field) {
            case "number": return numberField
            case "switch": return switchField
            case "choice": return choiceField
            case "color": return colorField
            case "template": return templateField
            }
            return textField
        }
    }

    // a text field that shows the value of the row; `edited` is what the user typed
    component ValueText: TextField {
        id: edit
        property string value: field.row.text
        property bool problemShown: field.row.error !== ""
        objectName: "field_" + field.row.name
        problem: problemShown
        enabled: field.row.enabled
        placeholderText: field.row.placeholder
        onValueChanged: if (text !== value) text = value
        Component.onCompleted: {
            text = value
            const cursor = field.inspector.takeFocus(field.rowKey)
            if (cursor >= 0) Qt.callLater(() => { edit.forceActiveFocus(); edit.cursorPosition = cursor })
        }
        onTextEdited: field.inspector.setValue(field.row.name, text)
        Keys.onEscapePressed: event => {
            if (text === value && !problemShown) { event.accepted = false; return }
            text = value
            field.inspector.revertField(field.row.name)
        }
    }

    Component {
        id: textField
        RowLayout {
            spacing: Theme.space.xs
            ValueText {
                id: textEdit
                Layout.fillWidth: true
            }
            IconButton {
                id: insertButton
                objectName: "insertIcon"
                visible: field.row.insertIcon
                iconName: "emoticon-outline"
                tip: "Insert an openHASP icon"
                onClicked: {
                    iconPicker.active = true
                    iconPicker.item.toggle()
                }
                Loader {
                    id: iconPicker
                    active: false
                    sourceComponent: IconPicker {
                        anchor: insertButton
                        inspector: field.inspector
                        onChosen: char => {
                            const at = textEdit.cursorPosition
                            textEdit.insert(at, char)
                            field.inspector.setValue(field.row.name, textEdit.text)
                            textEdit.forceActiveFocus()
                            textEdit.cursorPosition = at + char.length
                        }
                    }
                }
            }
        }
    }

    Component {
        id: numberField
        RowLayout {
            spacing: Theme.space.xs
            SpinBox {
                id: spin
                objectName: "field_" + field.row.name
                property int number: field.row.number
                Layout.fillWidth: true
                from: 0
                to: field.row.maximum
                enabled: field.row.enabled
                problem: field.row.error !== ""
                // what is typed applies at once, as in the widget window (Live preview shows it on the plate while
                // typing); the keystrokes of a field are one undo step (the inspector's `merge_key`)
                live: true
                // the number before the typing started, which Esc goes back to
                property int before: 0
                property bool typing: false
                // a number of the draft that comes from elsewhere (undo, another object) ends the typing
                onNumberChanged: if (value !== number) { typing = false; value = number }
                Component.onCompleted: value = number
                onActiveFocusChanged: if (!activeFocus) typing = false
                // a text that is no number yet (an empty field) keeps the value, so it isn't applied as 0
                valueFromText: (text, locale) => contentItem.acceptableInput ? Number.fromLocaleString(locale, text) : value
                function apply() {
                    if (value === number) return
                    if (!typing) {
                        typing = true
                        before = number
                    }
                    field.inspector.setValue(field.row.name, value)
                }
                // the buttons, the arrow keys, the wheel
                onValueModified: apply()
                // typing (`live` changes the value, without `valueModified`)
                onValueChanged: if (contentItem.activeFocus) apply()
                Keys.onEscapePressed: event => {
                    if (typing && before !== number) {
                        typing = false
                        // the value follows the number of the draft
                        field.inspector.setValue(field.row.name, before)
                        return
                    }
                    typing = false
                    if (value === number) { event.accepted = false; return }
                    value = number
                    field.inspector.revertField(field.row.name)
                }
            }
            Label {
                visible: field.row.suffix !== ""
                text: field.row.suffix
                color: Theme.colors.text_muted
            }
        }
    }

    Component {
        id: switchField
        Item {
            implicitHeight: Theme.controlHeight
            Switch {
                objectName: "field_" + field.row.name
                anchors.verticalCenter: parent.verticalCenter
                leftPadding: 0
                checked: field.row.checked
                enabled: field.row.enabled
                onToggled: field.inspector.setValue(field.row.name, checked)
            }
        }
    }

    Component {
        id: choiceField
        ComboBox {
            objectName: "field_" + field.row.name
            model: field.row.choices
            currentIndex: field.row.choiceIndex
            enabled: field.row.enabled
            wheelEnabled: activeFocus
            problem: field.row.error !== ""
            ToolTip.visible: hovered && !popup.visible
            ToolTip.text: field.row.tip
            onActivated: index => field.inspector.setChoice(field.row.name, index)
        }
    }

    Component {
        id: colorField
        RowLayout {
            spacing: Theme.space.xs
            ValueText {
                id: colorText
                Layout.fillWidth: true
            }
            AbstractButton {
                id: swatch
                objectName: "swatch_" + field.row.name
                implicitWidth: Theme.controlHeight + Theme.space.s
                implicitHeight: Theme.controlHeight
                activeFocusOnTab: true
                Accessible.name: "Pick a color"
                ToolTip.visible: hovered
                ToolTip.text: "Pick a color"
                hoverEnabled: true
                function toggle() {
                    picker.active = true
                    picker.item.toggle()
                }
                onClicked: toggle()
                Keys.onReturnPressed: toggle()
                Keys.onEnterPressed: toggle()
                background: Rectangle {
                    radius: Theme.radius.medium
                    // the swatch shows the value, not a color of the theme
                    color: field.row.swatch !== "" ? field.row.swatch : "transparent"
                    border.width: swatch.visualFocus ? Theme.focusWidth : Theme.borderWidth
                    border.color: swatch.visualFocus ? Theme.colors.focus : Theme.colors.control_border
                    Icon {
                        anchors.centerIn: parent
                        visible: field.row.swatch === ""
                        name: "help"
                        color: Theme.colors.text_muted
                    }
                }
                Loader {
                    id: picker
                    active: false
                    sourceComponent: ColorPicker {
                        anchor: swatch
                        colors: field.inspector
                        value: field.row.text
                        onPicked: text => {
                            colorText.text = text
                            field.inspector.setValue(field.row.name, text)
                        }
                    }
                }
            }
        }
    }

    Component {
        id: templateField
        TemplateField {
            objectName: "template_" + field.row.name
            rowKey: field.rowKey
            row: field.row
            inspector: field.inspector
            enabled: field.row.enabled
            onEdited: (text, cursor) => field.inspector.setTemplate(field.row.name, text)
            onReverted: field.inspector.revertField(field.row.name)
        }
    }
}

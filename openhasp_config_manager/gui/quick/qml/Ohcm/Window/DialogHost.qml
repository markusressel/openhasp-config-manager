// The question or the note of the window (`Dialogs` of window/dialogs.py, `dialog` a complete dict): a card over the
// dimmed window with a title, a text (rich text only where the backend says so), a detail, and by its kind a check box,
// a text field or a list to choose from; then the buttons. From xtouch-daemon's, with the field, the list and the box.
//
// Keys: Enter presses the button that accepts (highlighted), Esc the one that rejects, Tab goes through the field, the
// list, the box and the buttons. The focus goes back to where it was when the dialog closes.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Popup {
    id: host
    required property QtObject dialogs
    readonly property var dialog: dialogs.dialog
    // where the focus was before the dialog opened: it goes back there
    property Item before: null
    // the backend closed it (answered): a question that came meanwhile opens next, nothing is rejected
    property bool answered: false

    objectName: "dialog"
    parent: Overlay.overlay
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape
    x: Math.round((parent.width - width) / 2)
    y: Math.round((parent.height - height) / 2)
    padding: Theme.space.l
    width: Math.min(Theme.size.dialogWidth, parent ? parent.width - 2 * Theme.space.l : Theme.size.dialogWidth)

    function accept() {
        for (const button of dialog.buttons) {
            if (button.role === "accept") {
                dialogs.answer(button.id)
                return
            }
        }
    }

    // `dialogs` says when a question is open, and the popup follows it. The popup can also close by itself (Esc): that
    // rejects the question. A `visible` binding would break at the first such close.
    Connections {
        target: host.dialogs
        function onChanged() {
            if (host.dialogs.isOpen && !host.visible) host.open()
            else if (!host.dialogs.isOpen && host.visible) {
                host.answered = true
                host.close()
            }
        }
    }
    Component.onCompleted: if (dialogs.isOpen) open()
    onAboutToShow: {
        const window = host.parent ? host.parent.Window.window : null
        if (before === null) before = window ? window.activeFocusItem : null
    }
    onClosed: {
        const answered = host.answered
        host.answered = false
        if (dialogs.isOpen) {
            // closed by Esc: rejected; or answered while the next question came: that one shows
            if (answered) {
                open()
                return
            }
            dialogs.reject()
        }
        if (before) before.forceActiveFocus()
        before = null
    }
    onOpened: {
        // the field or the list takes the keys; else the button that accepts
        if (dialog.kind === "text") {
            field.forceActiveFocus()
            if (dialog.selected >= 0) field.select(0, Math.min(dialog.selected, field.length))
        }
        else if (dialog.kind === "choice") choices.forceActiveFocus()
        else {
            for (let i = 0; i < buttons.count; ++i) {
                if (buttons.itemAt(i).highlighted) buttons.itemAt(i).forceActiveFocus()
            }
        }
    }

    ColumnLayout {
        width: host.availableWidth
        spacing: Theme.space.m
        Keys.onReturnPressed: host.accept()
        Keys.onEnterPressed: host.accept()

        Label {
            objectName: "dialog_title"
            Layout.fillWidth: true
            text: host.dialog.title
            font.bold: true
            font.pointSize: Theme.fontSize.section
            wrapMode: Text.Wrap
        }
        Label {
            objectName: "dialog_text"
            Layout.fillWidth: true
            visible: text !== ""
            text: host.dialog.rich ? Theme.rich(host.dialog.text) : host.dialog.text
            textFormat: host.dialog.rich ? Text.RichText : Text.PlainText
            wrapMode: Text.Wrap
        }
        Label {
            objectName: "dialog_detail"
            Layout.fillWidth: true
            visible: text !== ""
            text: host.dialog.detail
            textFormat: Text.PlainText
            wrapMode: Text.Wrap
            color: Theme.colors.text_muted
            font.pointSize: Theme.fontSize.caption
        }
        Label {
            objectName: "dialog_label"
            Layout.fillWidth: true
            visible: host.dialog.kind !== "question" && text !== ""
            text: host.dialog.label
            wrapMode: Text.Wrap
        }
        TextField {
            id: field
            objectName: "dialog_field"
            Layout.fillWidth: true
            visible: host.dialog.kind === "text"
            text: host.dialog.value
            onTextEdited: host.dialogs.setValue(text)
            onAccepted: host.accept()
        }
        ListView {
            id: choices
            objectName: "dialog_choices"
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(contentHeight, 6 * Theme.controlHeight)
            visible: host.dialog.kind === "choice"
            clip: true
            model: host.dialog.kind === "choice" ? host.dialog.options : []
            currentIndex: host.dialog.current
            // the backend has the choice: the keys tell it, the list follows
            keyNavigationEnabled: false
            activeFocusOnTab: true
            Keys.onUpPressed: host.dialogs.setCurrent(Math.max(0, host.dialog.current - 1))
            Keys.onDownPressed: host.dialogs.setCurrent(Math.min(count - 1, host.dialog.current + 1))
            Keys.onReturnPressed: host.accept()
            Keys.onEnterPressed: host.accept()
            delegate: ItemDelegate {
                required property string modelData
                required property int index
                objectName: "dialog_choice_" + index
                width: ListView.view.width
                text: modelData
                highlighted: ListView.isCurrentItem
                focusPolicy: Qt.NoFocus
                onClicked: host.dialogs.setCurrent(index)
                onDoubleClicked: {
                    host.dialogs.setCurrent(index)
                    host.accept()
                }
            }
        }
        CheckBox {
            objectName: "dialog_check"
            Layout.fillWidth: true
            visible: host.dialog.check !== ""
            text: host.dialog.check
            checked: host.dialog.checked
            onToggled: host.dialogs.setChecked(checked)
        }
        RowLayout {
            Layout.topMargin: Theme.space.xs
            spacing: Theme.space.s
            Item { Layout.fillWidth: true }
            Repeater {
                id: buttons
                model: host.dialog.buttons
                Button {
                    required property var modelData
                    objectName: "dialog_" + modelData.id
                    text: modelData.text
                    highlighted: modelData.role === "accept"
                    onClicked: host.dialogs.answer(modelData.id)
                    Keys.onReturnPressed: host.dialogs.answer(modelData.id)
                    Keys.onEnterPressed: host.dialogs.answer(modelData.id)
                }
            }
        }
    }
}

// A drop-down list: its list opens inside the window, never as a popup window.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.impl
import QtQuick.Templates as T
import Ohcm
import Ohcm.Controls

T.ComboBox {
    id: control
    property bool problem: false

    implicitWidth: Math.ceil(Math.max(implicitBackgroundWidth + leftInset + rightInset,
                                      implicitContentWidth + leftPadding + rightPadding))
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset,
                             implicitContentHeight + topPadding + bottomPadding,
                             implicitIndicatorHeight + topPadding + bottomPadding)
    leftPadding: Theme.space.s
    rightPadding: Theme.space.s + indicator.width + spacing
    spacing: Theme.space.xs
    hoverEnabled: true

    delegate: ItemDelegate {
        required property var model
        required property int index
        width: ListView.view.width
        text: control.textRole ? model[control.textRole] : model.modelData
        font.weight: control.currentIndex === index ? Font.DemiBold : Font.Normal
        highlighted: control.highlightedIndex === index
        hoverEnabled: control.hoverEnabled
    }

    indicator: Icon {
        x: control.width - width - Theme.space.s
        y: control.topPadding + (control.availableHeight - height) / 2
        name: "chevron-down"
        color: Theme.colors.text_muted
        rotation: control.popup.visible ? 180 : 0
        Behavior on rotation { ResizeAnimation {} }
    }

    contentItem: T.TextField {
        text: control.editable ? control.editText : control.displayText
        enabled: control.editable
        autoScroll: control.editable
        readOnly: control.down
        inputMethodHints: control.inputMethodHints
        validator: control.validator
        selectByMouse: control.selectTextByMouse
        color: control.enabled ? Theme.colors.text : Theme.colors.text_muted
        selectionColor: Theme.colors.accent
        selectedTextColor: Theme.colors.on_accent
        verticalAlignment: Text.AlignVCenter
        font: control.font
    }

    // a drop-down you can type in is a field; one you can't is pressed like a button
    background: FieldFrame {
        implicitWidth: Theme.size.comboBoxWidth
        implicitHeight: Theme.controlHeight
        fill: control.editable ? Theme.colors.sunken : Theme.colors.raised
        typing: control.editable
        down: control.down
        hovered: control.hovered
        problem: control.problem
        focused: control.editable ? control.activeFocus : control.visualFocus
    }

    popup: T.Popup {
        popupType: T.Popup.Item
        y: control.height + Theme.space.xxs
        // the list, inside of the padding, as wide as its widest entry
        width: Math.max(control.width, Math.ceil(contentItem.implicitWidth) + leftPadding + rightPadding)
        height: Math.min(contentItem.implicitHeight + topPadding + bottomPadding,
                         control.Window.height - topMargin - bottomMargin)
        topMargin: Theme.space.s
        bottomMargin: Theme.space.s
        padding: Theme.space.xs
        font: control.font
        transformOrigin: Item.Top

        enter: PopupEnter {}
        exit: FadeOutTransition {}

        contentItem: ListView {
            objectName: "combo_list"
            clip: true
            implicitHeight: contentHeight
            // the widest entry as it is on its own: not `childrenRect`, the entries take the width of the list, so the
            // list would take its own width (a binding loop, and a list that never got narrower again)
            implicitWidth: {
                let widest = 0
                for (const entry of contentItem.children)
                    widest = Math.max(widest, entry.implicitWidth)
                return widest
            }
            model: control.delegateModel
            currentIndex: control.highlightedIndex
            highlightMoveDuration: 0
            boundsBehavior: Flickable.StopAtBounds
            T.ScrollIndicator.vertical: ScrollIndicator { }
        }

        background: PopupBackground {}
    }
}

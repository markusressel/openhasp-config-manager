// What a property is, when the mouse rests on its name (`inspector.help(key)`): its problems, then its name, its kind,
// what it does, the details of its part and state, and a link to the openHASP docs. A card of the window, wider than the
// view: it stays while the mouse is on the name or on the card, so its text can be selected and its link followed.
// Shift+F1 on a field shows it too (`showByKey`): then it takes the focus, Esc closes it and the focus goes back to the field.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Popup {
    id: card
    required property QtObject inspector
    property var content: ({ shown: false, issues: [], name: "", kind: "", summary: "", details: [], url: "" })
    // the name the mouse is on, and the one waiting to show
    property Item label: null
    property Item waiting: null
    property string waitingKey: ""
    // shown with the key: the item that had the focus, which gets it back
    property Item returnTo: null

    objectName: "helpCard"
    parent: Overlay.overlay
    focus: false
    modal: false
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    padding: Theme.space.m
    width: Math.min(Theme.size.dialogWidth - Theme.space.xl * 4, parent ? parent.width - 2 * Theme.space.s : 0)

    // The mouse came onto a name (or left it): the card shows after a while, and goes a while after the mouse left
    // both the name and the card.
    function hover(item, key, on) {
        if (on) {
            grace.stop()
            waiting = item
            waitingKey = key
            delay.restart()
        } else if (waiting === item) {
            delay.stop()
            waiting = null
            if (opened) grace.restart()
        }
    }

    function showFor(item, key) {
        content = inspector.help(key)
        if (!content.shown) return false
        label = item
        const at = item.mapToItem(parent, 0, 0)
        where = Qt.rect(at.x, at.y, item.width, item.height)
        open()
        return true
    }

    // Shift+F1 on a field: the card of the name of its row, with the focus; :return: whether there is one
    function showByKey(item, key, focused) {
        delay.stop()
        grace.stop()
        if (opened) close()
        returnTo = focused
        focus = true
        if (showFor(item, key)) return true
        returnTo = null
        focus = false
        return false
    }

    // The name the card is for, in the overlay, taken when it shows. The card goes above it, below it if there is no
    // room: a binding, since the height of the card is known only once its layout has the new content.
    property rect where: Qt.rect(0, 0, 0, 0)
    readonly property real above: where.y - height - Theme.space.xs
    x: Math.round(Math.max(Theme.space.s, Math.min(where.x, (parent ? parent.width : 0) - width - Theme.space.s)))
    y: Math.round(above >= Theme.space.s ? above : where.y + where.height + Theme.space.xs)

    Timer {
        id: delay
        interval: Theme.tipDelay
        onTriggered: if (card.waiting) card.showFor(card.waiting, card.waitingKey)
    }
    Timer {
        id: grace
        interval: Theme.tipDelay
        onTriggered: if (!cardHover.hovered && !card.focus) card.close()
    }
    // a name that goes (the selection changed) takes its card along
    Connections {
        target: card.label
        function onVisibleChanged() { if (card.label && !card.label.visible) card.close() }
    }
    onClosed: {
        label = null
        focus = false
        const back = returnTo
        returnTo = null
        // after the popup gave the focus back to what it thinks had it
        if (back) Qt.callLater(() => { if (back.visible) back.forceActiveFocus() })
    }

    HoverHandler {
        id: cardHover
        onHoveredChanged: if (hovered) grace.stop(); else grace.restart()
    }

    contentItem: ColumnLayout {
        spacing: Theme.space.s
        Repeater {
            model: card.content.issues
            RowLayout {
                required property var modelData
                spacing: Theme.space.xs
                Dot {
                    Layout.alignment: Qt.AlignTop | Qt.AlignHCenter
                    Layout.topMargin: Theme.space.xs
                    hue: modelData.severity === "error" ? Theme.colors.error
                        : modelData.severity === "warning" ? Theme.colors.warning : Theme.colors.text_muted
                }
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: modelData.text
                }
            }
        }
        RowLayout {
            visible: card.content.name !== ""
            spacing: Theme.space.s
            TextEdit {
                objectName: "helpCard_name"
                readOnly: true
                selectByMouse: true
                text: card.content.name
                font.family: Theme.codeFont
                font.bold: true
                color: Theme.colors.accent
                selectionColor: Theme.colors.accent
                selectedTextColor: Theme.colors.on_accent
            }
            Item { Layout.fillWidth: true }
            Chip {
                text: card.content.kind
                hue: Theme.colors.tone_neutral
            }
        }
        TextEdit {
            Layout.fillWidth: true
            visible: card.content.summary !== ""
            readOnly: true
            selectByMouse: true
            wrapMode: Text.Wrap
            textFormat: TextEdit.RichText
            text: Theme.tip(card.content.summary)
            color: Theme.colors.text
            selectionColor: Theme.colors.accent
            selectedTextColor: Theme.colors.on_accent
        }
        GridLayout {
            visible: card.content.details.length > 0
            columns: 2
            columnSpacing: Theme.space.s
            rowSpacing: Theme.space.xxs
            Repeater {
                model: card.content.details
                Label {
                    required property var modelData
                    text: modelData.label
                    color: Theme.colors.text_muted
                    Layout.row: index
                    Layout.column: 0
                    required property int index
                }
            }
            Repeater {
                model: card.content.details
                Label {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    Layout.row: index
                    Layout.column: 1
                    wrapMode: Text.Wrap
                    textFormat: Text.RichText
                    text: Theme.tip(modelData.text)
                }
            }
        }
        Divider {
            Layout.fillWidth: true
            visible: card.content.url !== ""
        }
        Label {
            objectName: "helpCard_link"
            visible: card.content.url !== ""
            // linkColor works for StyledText only
            textFormat: Text.StyledText
            text: "<a href=\"" + card.content.url + "\">View in the openHASP docs</a>"
            font.pointSize: Theme.fontSize.caption
            onLinkActivated: link => Qt.openUrlExternally(link)
            HoverHandler { cursorShape: Qt.PointingHandCursor }
        }
    }
}

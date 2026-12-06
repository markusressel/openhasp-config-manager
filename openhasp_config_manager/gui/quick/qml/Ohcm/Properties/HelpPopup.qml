// What a property is, when the mouse rests on its name (`inspector.help(key)`): its problems, then its name, its kind,
// what it does, the details of its part and state, and a link to the openHASP docs (a `HelpCard`). A card of the window,
// wider than the view: it stays while the mouse is on the name or on the card, so its text can be selected and its link
// followed.
// Shift+F1 on a field shows it too (`showByKey`): then it takes the focus, Esc closes it and the focus goes back to the field.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Popup {
    id: card
    required property QtObject inspector
    // an item of the view: the card goes into the overlay of its window (the main window, or that of the floating view)
    required property Item view
    property var content: ({ shown: false, issues: [], name: "", kind: "", summary: "", details: [], url: "" })
    // the name the mouse is on, and the one waiting to show
    property Item label: null
    property Item waiting: null
    property string waitingKey: ""
    // shown with the key: the item that had the focus, which gets it back
    property Item returnTo: null

    objectName: "helpCard"
    parent: view.Overlay.overlay
    focus: false
    modal: false
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    padding: 0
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

    // the card is the popup: built when it first shows
    property bool built: false
    onAboutToShow: built = true
    background: null
    contentItem: Loader {
        active: card.built
        sourceComponent: HelpCard {
            help: card.content
            issues: card.content.issues
        }
    }
}

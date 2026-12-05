// The button of a tool window on a rail: its icon and title, turned along the rail like in IntelliJ (bottom to top on
// the left, top to bottom on the right). A click (or Space, Enter) opens or closes its view, a drag moves it to another
// group or rail, the context menu (right click, the Menu key, Shift+F10) has *Close* and *Move to*. Checked is whether
// its view is open, from the backend: the button keeps no state of its own.
import QtQuick
import QtQuick.Controls
import QtQuick.Templates as T
import Ohcm
import Ohcm.Controls

T.AbstractButton {
    id: button
    required property Item area
    required property string side
    required property string slot
    required property string key
    required property var row
    readonly property string name: key
    readonly property bool vertical: side !== "bottom"
    readonly property bool dragged: area.dragName === name

    // the icon and the title in a line, before it is turned: whole pixels, so it is sharp after the turn
    readonly property int lineLength: Theme.iconSize.medium + Theme.space.xs + Math.ceil(label.implicitWidth)
    readonly property int lineThickness: Math.max(Theme.iconSize.medium, Math.ceil(label.implicitHeight))
    readonly property int inset: Math.round((Theme.size.rail - lineThickness) / 2)

    objectName: "railButton_" + name
    checkable: false
    checked: row.open
    focusPolicy: Qt.StrongFocus
    hoverEnabled: true
    implicitWidth: vertical ? Theme.size.rail : lineLength + 2 * Theme.space.s
    implicitHeight: vertical ? lineLength + 2 * Theme.space.s : Theme.size.rail
    opacity: dragged ? 0.35 : 1
    Accessible.name: row.title
    Accessible.role: Accessible.Button

    onClicked: area.tools.toggle(name)
    Keys.onReturnPressed: area.tools.toggle(name)
    Keys.onEnterPressed: area.tools.toggle(name)
    Keys.onMenuPressed: area.openMenu(name, button, button.width / 2, button.height / 2)
    Keys.onPressed: event => {
        if (event.key === Qt.Key_F10 && (event.modifiers & Qt.ShiftModifier)) {
            area.openMenu(name, button, button.width / 2, button.height / 2)
            event.accepted = true
        }
    }
    ToolTip.visible: hovered && !area.dragName
    ToolTip.text: row.tip
    ToolTip.delay: Theme.tipDelay

    background: SurfaceFill {
        radius: Theme.radius.small
        hovered: button.hovered
        down: button.down
        selected: button.checked
        border.width: button.visualFocus ? Theme.focusWidth : 0
        border.color: Theme.colors.focus
    }

    contentItem: Item {
        Row {
            id: line
            width: button.lineLength
            height: button.lineThickness
            spacing: Theme.space.xs
            // turned about its top left corner, then moved back into the button
            transform: [
                Rotation { angle: button.side === "left" ? -90 : button.side === "right" ? 90 : 0 },
                Translate {
                    x: button.side === "right" ? button.inset + button.lineThickness
                       : button.side === "left" ? button.inset : Theme.space.s
                    y: button.side === "left" ? button.lineLength + Theme.space.s
                       : button.side === "right" ? Theme.space.s : button.inset
                }
            ]

            Icon {
                y: Math.round((button.lineThickness - height) / 2)
                name: button.row.icon
                size: Theme.iconSize.medium
                color: button.checked ? Theme.colors.text : Theme.colors.text_muted
            }
            Label {
                id: label
                y: Math.round((button.lineThickness - height) / 2)
                text: button.row.title
                color: button.checked ? Theme.colors.text : Theme.colors.text_muted
            }
        }
    }

    DragHandler {
        target: null
        onActiveChanged: active ? button.area.dragStarted(button, centroid.scenePressPosition)
                                : button.area.dropped(centroid.scenePosition)
        onCentroidChanged: if (active) button.area.dragMoved(centroid.scenePosition)
    }
    TapHandler {
        acceptedButtons: Qt.RightButton
        onTapped: eventPoint => {
            const at = button.mapFromItem(null, eventPoint.scenePosition)
            button.area.openMenu(button.name, button, at.x, at.y)
        }
    }
}

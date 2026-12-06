// A color picker, a popover at its `anchor` (the swatch of a color property, a color string of the code editor): a square
// of the saturation and the value, a bar of the hue, the color from before and the new one, the channels (A, R, G, B,
// 0..255) and the text. `colors` reads and writes color texts (`parseColor`, `colorText`: gui/quick/colors.py). Every
// change is `picked` at once (written like the color before it, with an alpha below 255 as #AARRGGBB);
// Enter closes it, Esc goes back to the color from before and closes it. Tab goes through the square, the bar, the
// channels and the text; the arrow keys move in the square and the bar, and step a channel (Shift: by 16).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Popover {
    id: picker
    required property QtObject colors
    // the text of the field: the color from before when the picker opens
    property string value: ""
    property string before: ""
    property color beforeColor: current
    // 0..1, the hue of a gray stays as it was
    property real hue: 0
    property real saturation: 0
    property real brightness: 1
    property real alpha: 1
    readonly property color current: Qt.hsva(hue, saturation, brightness, alpha)
    // the side of the square and the length of the bar
    readonly property int side: Theme.controlHeight * 6
    signal picked(string text)

    objectName: "colorPicker"
    title: "Pick a color"
    preferredWidth: side + 2 * padding
    // Esc goes back to the color from before (see `revert`)
    closePolicy: Popup.CloseOnPressOutside | Popup.CloseOnPressOutsideParent

    function show(text) {
        const color = picker.colors.parseColor(text)
        showRgba(color.red, color.green, color.blue, color.alpha)
    }

    // the square, the bar and the channels show a color of channels 0..255
    function showRgba(red, green, blue, alphaChannel) {
        const parsed = Qt.rgba(red / 255, green / 255, blue / 255, alphaChannel / 255)
        if (parsed.hsvSaturation > 0 && parsed.hsvValue > 0) hue = Math.max(0, parsed.hsvHue)
        saturation = parsed.hsvSaturation
        brightness = parsed.hsvValue
        alpha = alphaChannel / 255
        channels.show([alphaChannel, red, green, blue])
    }

    // the square, the bar or the keys changed the color
    function emit() {
        const color = current
        const values = [Math.round(alpha * 255), Math.round(color.r * 255), Math.round(color.g * 255), Math.round(color.b * 255)]
        channels.show(values)
        pick(values)
    }

    // a channel was typed or stepped: the others keep their values
    function setChannel(index, value) {
        const values = channels.values()
        values[index] = Math.max(0, Math.min(255, value))
        showRgba(values[1], values[2], values[3], values[0])
        pick(values)
    }

    function pick(values) {
        const text = picker.colors.colorText(before, values[1], values[2], values[3], values[0])
        hex.text = text
        picked(text)
    }

    function revert() {
        if (value !== before) picked(before)
        close()
    }

    onAboutToShow: {
        before = value
        show(value)
        beforeColor = current
        hex.text = value
    }
    onOpened: square.forceActiveFocus()

    FocusScope {
        Layout.fillWidth: true
        implicitHeight: column.implicitHeight
        Keys.onEscapePressed: picker.revert()
        Keys.onReturnPressed: picker.close()
        Keys.onEnterPressed: picker.close()

        Column {
            id: column
            width: parent.width
            spacing: Theme.space.s

            // the saturation (left to right) and the value (top to bottom) of the hue
            Rectangle {
                id: square
                objectName: "colorPicker_square"
                width: picker.side
                height: picker.side
                radius: Theme.radius.small
                activeFocusOnTab: true
                // white to the hue, then black over it: the colors of the color, not of the theme
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: Qt.hsva(0, 0, 1, 1) }
                    GradientStop { position: 1; color: Qt.hsva(picker.hue, 1, 1, 1) }
                }
                border.width: activeFocus ? Theme.focusWidth : Theme.borderWidth
                border.color: activeFocus ? Theme.colors.focus : Theme.colors.control_border
                Rectangle {
                    anchors.fill: parent
                    radius: parent.radius
                    gradient: Gradient {
                        GradientStop { position: 0; color: Qt.hsva(0, 0, 0, 0) }
                        GradientStop { position: 1; color: Qt.hsva(0, 0, 0, 1) }
                    }
                }
                Handle {
                    x: Math.round(picker.saturation * square.width - width / 2)
                    y: Math.round((1 - picker.brightness) * square.height - height / 2)
                }
                MouseArea {
                    anchors.fill: parent
                    function at(mouse) {
                        picker.saturation = Math.max(0, Math.min(1, mouse.x / width))
                        picker.brightness = 1 - Math.max(0, Math.min(1, mouse.y / height))
                        picker.emit()
                    }
                    onPressed: mouse => { square.forceActiveFocus(); at(mouse) }
                    onPositionChanged: mouse => at(mouse)
                }
                Keys.onPressed: event => {
                    const step = 1 / 50
                    if (event.key === Qt.Key_Left) picker.saturation = Math.max(0, picker.saturation - step)
                    else if (event.key === Qt.Key_Right) picker.saturation = Math.min(1, picker.saturation + step)
                    else if (event.key === Qt.Key_Up) picker.brightness = Math.min(1, picker.brightness + step)
                    else if (event.key === Qt.Key_Down) picker.brightness = Math.max(0, picker.brightness - step)
                    else return
                    picker.emit()
                    event.accepted = true
                }
            }

            // the hue
            Rectangle {
                id: bar
                objectName: "colorPicker_hue"
                width: picker.side
                height: Theme.controlHeight / 2
                radius: Theme.radius.small
                activeFocusOnTab: true
                border.width: activeFocus ? Theme.focusWidth : Theme.borderWidth
                border.color: activeFocus ? Theme.colors.focus : Theme.colors.control_border
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0 / 6; color: Qt.hsva(0 / 6, 1, 1, 1) }
                    GradientStop { position: 1 / 6; color: Qt.hsva(1 / 6, 1, 1, 1) }
                    GradientStop { position: 2 / 6; color: Qt.hsva(2 / 6, 1, 1, 1) }
                    GradientStop { position: 3 / 6; color: Qt.hsva(3 / 6, 1, 1, 1) }
                    GradientStop { position: 4 / 6; color: Qt.hsva(4 / 6, 1, 1, 1) }
                    GradientStop { position: 5 / 6; color: Qt.hsva(5 / 6, 1, 1, 1) }
                    GradientStop { position: 6 / 6; color: Qt.hsva(0, 1, 1, 1) }
                }
                Handle {
                    x: Math.round(picker.hue * bar.width - width / 2)
                    y: Math.round((bar.height - height) / 2)
                }
                MouseArea {
                    anchors.fill: parent
                    function at(mouse) {
                        picker.hue = Math.max(0, Math.min(0.999, mouse.x / width))
                        picker.emit()
                    }
                    onPressed: mouse => { bar.forceActiveFocus(); at(mouse) }
                    onPositionChanged: mouse => at(mouse)
                }
                Keys.onPressed: event => {
                    const step = 1 / 120
                    if (event.key === Qt.Key_Left) picker.hue = Math.max(0, picker.hue - step)
                    else if (event.key === Qt.Key_Right) picker.hue = Math.min(0.999, picker.hue + step)
                    else return
                    picker.emit()
                    event.accepted = true
                }
            }

            // the color from before and the new one
            Row {
                Rectangle {
                    objectName: "colorPicker_before"
                    width: picker.side / 2
                    height: Theme.controlHeight * 3 / 4
                    color: picker.beforeColor
                    border.color: Theme.colors.control_border
                    HoverTip { text: "The color from before" }
                }
                Rectangle {
                    objectName: "colorPicker_new"
                    width: picker.side / 2
                    height: Theme.controlHeight * 3 / 4
                    color: picker.current
                    border.color: Theme.colors.control_border
                    HoverTip { text: "The new color" }
                }
            }

            // the channels, each 0..255
            Row {
                id: channels
                spacing: Theme.space.xs
                readonly property int fieldWidth: Math.floor((picker.side - 3 * spacing) / 4)
                // the values of the fields, A R G B
                function values() {
                    const result = []
                    for (let index = 0; index < 4; index++) result.push(parseInt(channelFields.itemAt(index).field.text) || 0)
                    return result
                }
                // shows values in the fields, except in the one that is typed into
                function show(values) {
                    for (let index = 0; index < 4; index++) {
                        const field = channelFields.itemAt(index).field
                        if (!field.activeFocus) field.text = values[index]
                    }
                }
                Repeater {
                    id: channelFields
                    model: [
                        { name: "A", tip: "Alpha. A color with an alpha is written as #AARRGGBB, openHASP itself uses #RRGGBB." },
                        { name: "R", tip: "Red" },
                        { name: "G", tip: "Green" },
                        { name: "B", tip: "Blue" }
                    ]
                    Column {
                        id: channel
                        required property var modelData
                        required property int index
                        property alias field: channelField
                        width: channels.fieldWidth
                        spacing: Theme.space.xxs
                        Label {
                            width: parent.width
                            horizontalAlignment: Text.AlignHCenter
                            text: channel.modelData.name
                            font.pointSize: Theme.fontSize.caption
                            color: Theme.colors.text_muted
                        }
                        TextField {
                            id: channelField
                            objectName: "colorPicker_" + channel.modelData.name
                            width: parent.width
                            horizontalAlignment: Text.AlignHCenter
                            validator: IntValidator { bottom: 0; top: 255 }
                            ToolTip.visible: hovered
                            ToolTip.text: channel.modelData.tip
                            onTextEdited: if (acceptableInput) picker.setChannel(channel.index, parseInt(text))
                            onActiveFocusChanged: if (activeFocus) selectAll()
                            Keys.onPressed: event => {
                                const step = event.modifiers & Qt.ShiftModifier ? 16 : 1
                                let value = parseInt(text) || 0
                                if (event.key === Qt.Key_Up) value += step
                                else if (event.key === Qt.Key_Down) value -= step
                                else return
                                value = Math.max(0, Math.min(255, value))
                                text = value
                                picker.setChannel(channel.index, value)
                                event.accepted = true
                            }
                        }
                    }
                }
            }

            TextField {
                id: hex
                objectName: "colorPicker_text"
                width: picker.side
                ToolTip.visible: hovered
                ToolTip.text: "#RGB, #RRGGBB or #AARRGGBB"
                // the picker follows the text while it is a color
                onTextEdited: {
                    if (picker.colors.parseColor(text.trim()).valid) {
                        picker.show(text.trim())
                        picker.picked(text.trim())
                    }
                }
                // what is typed and is no color goes: the text shows the color as it is
                onEditingFinished: {
                    if (!picker.colors.parseColor(text.trim()).valid) text = picker.value
                }
            }
        }
    }

    // a ring that stands out on any color: white in black
    component Handle: Rectangle {
        width: Theme.space.m
        height: width
        radius: width / 2
        color: "transparent"
        border.width: Theme.focusWidth
        border.color: Qt.hsva(0, 0, 1, 1)
        Rectangle {
            anchors.fill: parent
            anchors.margins: -1
            radius: width / 2
            color: "transparent"
            border.width: Theme.borderWidth
            border.color: Qt.hsva(0, 0, 0, 1)
        }
    }
}

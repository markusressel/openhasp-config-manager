// The color picker of a color property, a popover at its swatch: a square of the saturation and the value, a bar of
// the hue, the color from before and the new one, and the text. Every change is `picked` at once (written like the
// color before it: `inspector.colorText`); Enter closes it, Esc goes back to the color from before and closes it.
// The arrow keys move in the square, and in the bar while it has the focus.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Popover {
    id: picker
    required property QtObject inspector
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
        const color = inspector.parseColor(text)
        const parsed = Qt.rgba(color.red / 255, color.green / 255, color.blue / 255, color.alpha / 255)
        if (parsed.hsvSaturation > 0 && parsed.hsvValue > 0) hue = Math.max(0, parsed.hsvHue)
        saturation = parsed.hsvSaturation
        brightness = parsed.hsvValue
        alpha = parsed.a
    }

    function emit() {
        const color = current
        const text = inspector.colorText(before, Math.round(color.r * 255), Math.round(color.g * 255),
                                         Math.round(color.b * 255), Math.round(alpha * 255))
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
                border.width: activeFocus ? Theme.focusWidth : 1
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
                border.width: activeFocus ? Theme.focusWidth : 1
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

            TextField {
                id: hex
                objectName: "colorPicker_text"
                width: picker.side
                ToolTip.visible: hovered
                ToolTip.text: "#RGB, #RRGGBB or #AARRGGBB"
                // the picker follows the text while it is a color
                onTextEdited: {
                    if (picker.inspector.parseColor(text.trim()).valid) {
                        picker.show(text.trim())
                        picker.picked(text.trim())
                    }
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
            border.width: 1
            border.color: Qt.hsva(0, 0, 0, 1)
        }
    }
}

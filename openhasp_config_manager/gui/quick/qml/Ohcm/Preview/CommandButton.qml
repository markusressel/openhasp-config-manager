// A button of a floating bar that runs a command of the menus (`app.commands`): enabled and checked as the command
// says. With `showText` it shows its text next to the icon. A click leaves the keyboard focus on the plate (Tab still
// reaches it).
import QtQuick
import QtQuick.Controls

ToolButton {
    id: button
    required property QtObject commands
    required property string command
    property string iconName
    property string tip
    property bool showText: false

    objectName: "previewButton_" + command
    icon.source: "image://icon/" + iconName
    display: showText ? AbstractButton.TextBesideIcon : AbstractButton.IconOnly
    enabled: commands.enabledMap[command] === true
    checkable: false
    checked: commands.checkedMap[command] === true
    focusPolicy: Qt.TabFocus
    Accessible.name: tip
    ToolTip.visible: hovered && tip !== ""
    ToolTip.text: tip
    onClicked: commands.trigger(command)
}

// Help > Keyboard shortcuts: the keys of the window from the same data as the menus (`app.shell.keys`), by menu, in two
// columns so all of them fit under the menu bar.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Popover {
    id: popover
    required property QtObject shell

    objectName: "keysPopover"
    title: "Keyboard shortcuts"
    preferredWidth: 2 * Theme.size.dialogWidth

    content: GridLayout {
        Layout.fillWidth: true
        columns: 2
        columnSpacing: Theme.space.xl
        rowSpacing: Theme.space.s

        Repeater {
            model: popover.shell.keys
            ColumnLayout {
                required property var modelData
                Layout.fillWidth: true
                // the columns share the width
                Layout.preferredWidth: 1
                Layout.alignment: Qt.AlignTop
                spacing: Theme.space.xxs

                Label {
                    text: modelData.title
                    font.bold: true
                    color: Theme.colors.text_muted
                    font.pointSize: Theme.fontSize.caption
                }
                Label {
                    Layout.fillWidth: true
                    visible: modelData.note !== ""
                    text: modelData.note
                    wrapMode: Text.Wrap
                    color: Theme.colors.text_muted
                    font.pointSize: Theme.fontSize.caption
                }
                Repeater {
                    model: modelData.items
                    delegate: RowLayout {
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: Theme.space.m
                        // the keys, then what they do; long ones wrap (nothing is cut off)
                        Label {
                            objectName: "keysPopover_keys"
                            Layout.preferredWidth: Math.round(Theme.size.dialogWidth * 0.5)
                            Layout.alignment: Qt.AlignTop
                            text: modelData.keys
                            font.family: Theme.codeFont
                            wrapMode: Text.Wrap
                        }
                        Label {
                            objectName: "keysPopover_text"
                            Layout.fillWidth: true
                            Layout.alignment: Qt.AlignTop
                            text: modelData.text
                            wrapMode: Text.Wrap
                        }
                    }
                }
            }
        }
    }
}

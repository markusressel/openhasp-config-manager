// The Devices view (`app.devices`): a row per device of the config directory (`devices.rows`). An open device (one
// with a tab) shows its plate: the connection as a pill, the page the plate shows, what is wrong, and a button for
// Live preview; the others are dimmed. A click (or Space, Enter) opens the tab of the device, the right button or the
// Menu key its context menu. Below the list: the problems of a deployment that failed (`draftActions.deployProblems`),
// each opening its file at its line.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls
import Ohcm.Window

PartScope {
    id: view
    readonly property QtObject devices: app.devices
    readonly property QtObject draftActions: app.draftActions

    part: "devices"
    // a compact view: as high as its content
    implicitHeight: Math.ceil(column.implicitHeight)

    function openMenu(name, item, x, y) {
        deviceMenu.name = name
        deviceMenu.entries = devices.menu(name)
        deviceMenu.popup(item, x, y)
    }

    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width
        contentHeight: column.implicitHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}

        Column {
            id: column
            width: flick.width
            topPadding: Theme.space.xs
            bottomPadding: Theme.space.xs
            spacing: Theme.space.xs

            // why there are no rows (loading, an error, no devices)
            Reveal {
                width: parent.width
                shown: view.devices.message !== ""
                Label {
                    objectName: "devicesMessage"
                    leftPadding: Theme.space.m
                    rightPadding: Theme.space.m
                    text: view.devices.message
                    color: Theme.colors.text_muted
                    wrapMode: Text.Wrap
                }
            }

            AnimatedList {
                id: list
                objectName: "devicesList"
                width: parent.width
                model: view.devices.rows
                delegate: deviceRow
            }

            Reveal {
                id: problems
                objectName: "deployProblems"
                width: parent.width
                shown: view.draftActions.deployProblemsDevice !== ""
                // the Loader of the Reveal sizes its content: the card keeps a margin in an item around it
                Item {
                    implicitHeight: Math.ceil(card.implicitHeight)
                    DeployProblems {
                        id: card
                        x: Theme.space.s
                        width: parent.width - 2 * Theme.space.s
                        app: view.app
                    }
                }
            }
        }
    }

    Connections {
        target: view.devices
        // new problems of a deployment: they come into view
        function onProblemsShown() {
            Qt.callLater(() => flick.contentY = Math.max(0, Math.min(problems.y, flick.contentHeight - flick.height)))
        }
    }

    Component {
        id: deviceRow
        AbstractButton {
            id: device
            required property string key
            required property var row
            readonly property var values: row

            objectName: "device_" + key
            width: ListView.view.width
            implicitHeight: Math.max(Theme.controlHeight, Math.ceil(content.implicitHeight) + 2 * Theme.space.xs)
            focusPolicy: Qt.StrongFocus
            hoverEnabled: true
            padding: 0
            Accessible.name: key
            ToolTip.visible: hovered
            ToolTip.delay: Theme.tipDelayLong
            ToolTip.text: values.tooltip

            onClicked: view.devices.open(key)
            Keys.onReturnPressed: view.devices.open(key)
            Keys.onEnterPressed: view.devices.open(key)
            Keys.onMenuPressed: view.openMenu(key, device, 0, device.height)
            Keys.onPressed: event => {
                if (event.key === Qt.Key_F10 && (event.modifiers & Qt.ShiftModifier)) {
                    view.openMenu(key, device, 0, device.height)
                    event.accepted = true
                }
            }

            TapHandler {
                acceptedButtons: Qt.RightButton
                onTapped: eventPoint => view.openMenu(device.key, device, Math.round(eventPoint.position.x),
                                                      Math.round(eventPoint.position.y))
            }

            background: Rectangle {
                color: device.values.active ? Theme.tint(Theme.colors.accent, Theme.wash.rest)
                     : device.hovered ? Theme.tint(Theme.colors.text, Theme.wash.hover) : "transparent"
                border.width: device.visualFocus ? Theme.focusWidth : 0
                border.color: Theme.colors.focus
                Behavior on color { ColorFade {} }
                // the device of the active tab: a line in the accent at its left
                Rectangle {
                    visible: device.values.active
                    width: Theme.focusWidth
                    height: parent.height
                    color: Theme.colors.accent
                }
            }

            contentItem: Item {
                ColumnLayout {
                    id: content
                    anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter }
                    anchors.leftMargin: Theme.space.m
                    anchors.rightMargin: Theme.space.xs
                    spacing: 0

                    RowLayout {
                        spacing: Theme.space.s
                        Layout.fillWidth: true
                        // the connection as a dot in its tone, the broadcast icon while Live preview is on
                        Item {
                            implicitWidth: Theme.iconSize.small
                            implicitHeight: Theme.iconSize.small
                            Dot {
                                objectName: "deviceDot_" + device.key
                                anchors.centerIn: parent
                                visible: !device.values.live
                                on: device.values.open
                                hue: Theme.tone(device.values.tone)
                                offHue: Theme.colors.text_muted
                            }
                            Icon {
                                visible: device.values.live
                                name: "broadcast"
                                size: Theme.iconSize.small
                                color: Theme.tone(device.values.tone)
                            }
                        }
                        Label {
                            objectName: "deviceName_" + device.key
                            Layout.fillWidth: true
                            text: device.key
                            elide: Text.ElideRight
                            font.bold: device.values.open
                            color: device.values.open ? Theme.colors.text : Theme.colors.text_muted
                        }
                        Label {
                            visible: !device.values.open
                            text: device.values.connection
                            font.pointSize: Theme.fontSize.caption
                            color: Theme.colors.text_muted
                        }
                        IconButton {
                            objectName: "deviceLive_" + device.key
                            visible: device.values.open
                            implicitWidth: Theme.size.pillHeight
                            implicitHeight: Theme.size.pillHeight
                            focusPolicy: Qt.TabFocus
                            iconName: "broadcast"
                            checkable: true
                            checked: device.values.live
                            icon.width: Theme.iconSize.small
                            icon.height: Theme.iconSize.small
                            tip: device.values.live ? "Live preview is on: click to turn it off"
                                                 : "Live preview: show the draft on the plate while you edit it"
                            onToggled: {
                                view.devices.setLive(device.key, checked)
                                // the plate says whether it is on (it may refuse, or ask): the button follows it again
                                checked = Qt.binding(() => device.values.live)
                            }
                        }
                    }
                    // an open device: its plate, and the page it shows
                    RowLayout {
                        visible: device.values.open
                        Layout.fillWidth: true
                        Layout.leftMargin: Theme.iconSize.small + Theme.space.s
                        Layout.bottomMargin: Theme.space.xxs
                        spacing: Theme.space.s
                        Pill {
                            objectName: "deviceConnection_" + device.key
                            text: device.values.connection
                            tone: device.values.tone
                        }
                        Label {
                            objectName: "devicePage_" + device.key
                            Layout.fillWidth: true
                            text: device.values.page
                            elide: Text.ElideRight
                            font.pointSize: Theme.fontSize.caption
                            color: Theme.colors.text_muted
                        }
                    }
                    Label {
                        objectName: "deviceProblems_" + device.key
                        visible: device.values.problems !== ""
                        Layout.fillWidth: true
                        leftPadding: Theme.iconSize.small + Theme.space.s
                        text: device.values.problems
                        wrapMode: Text.Wrap
                        font.pointSize: Theme.fontSize.caption
                        color: Theme.tone("warn")
                    }
                }
            }
        }
    }

    Menu {
        id: deviceMenu
        objectName: "deviceMenu"
        property string name: ""
        property var entries: view.devices.menu("")

        component Entry: MenuItem {
            required property string what
            readonly property var entry: deviceMenu.entries[what]
            objectName: "deviceMenu_" + what
            text: entry.text
            icon.source: "image://icon/" + entry.icon
            enabled: entry.enabled
            onTriggered: {
                // a triggered checkable item checks itself: the binding comes back from the backend
                if (checkable)
                    checked = Qt.binding(() => entry.checked)
                view.devices.act(deviceMenu.name, what)
            }
        }

        Entry { what: "open" }
        Entry { what: "close" }
        Entry {
            what: "live"
            checkable: true
            checked: entry.checked
        }
        MenuSeparator {}
        Entry { what: "deploy" }
        Entry { what: "restore_plate" }
        Entry { what: "reboot" }
        MenuSeparator {}
        Entry { what: "config" }
    }
}

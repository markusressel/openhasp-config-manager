// The Live device view (`app.liveDevice`): the controls of the plate of the active tab (screen on/off, brightness,
// pages, reboot), how often to take a screenshot of it, when the last one was taken (or why it failed), and the last
// screenshot, scaled to fit. *Refresh* is a button in the header of the view.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls
import Ohcm.Window
import OhcmDevicesNative

PartScope {
    id: view
    readonly property QtObject live: app.liveDevice

    part: "liveDevice"

    ColumnLayout {
        anchors { fill: parent; margins: Theme.space.s }
        spacing: Theme.space.xs

        // the controls of the plate
        RowLayout {
            objectName: "deviceControls"
            Layout.fillWidth: true
            enabled: view.live.controlsEnabled
            spacing: Theme.space.xxs

            component ControlButton: IconButton {
                implicitWidth: Theme.controlHeight
                implicitHeight: Theme.controlHeight
            }

            ControlButton {
                objectName: "screenOn"
                iconName: "lightbulb-on"
                tip: "Turn the screen on"
                onClicked: view.live.turnOn()
            }
            ControlButton {
                objectName: "screenOff"
                iconName: "lightbulb-outline"
                tip: "Turn the screen off"
                onClicked: view.live.turnOff()
            }
            Slider {
                id: brightness
                objectName: "brightness"
                Layout.fillWidth: true
                Layout.maximumWidth: Theme.size.sliderLength
                from: 1
                to: 100
                stepSize: 1
                value: view.live.brightness
                onMoved: view.live.setBrightness(Math.round(value))
                ToolTip.visible: hovered || pressed
                ToolTip.delay: Theme.tipDelay
                ToolTip.text: "Brightness of the screen: " + Math.round(value) + ". The preview is darkened the same way."
            }
            Divider { vertical: true; Layout.preferredWidth: 1; Layout.preferredHeight: Theme.size.pillHeight }
            ControlButton {
                objectName: "previousPage"
                iconName: "arrow-left"
                tip: "Previous page on the device"
                onClicked: view.live.previousPage()
            }
            ControlButton {
                objectName: "homePage"
                iconName: "home"
                tip: "Home page on the device"
                onClicked: view.live.homePage()
            }
            ControlButton {
                objectName: "nextPage"
                iconName: "arrow-right"
                tip: "Next page on the device"
                onClicked: view.live.nextPage()
            }
            Divider { vertical: true; Layout.preferredWidth: 1; Layout.preferredHeight: Theme.size.pillHeight }
            ControlButton {
                objectName: "reboot"
                iconName: "restart"
                tip: "Reboot the device"
                onClicked: view.live.reboot()
            }
            Item { Layout.fillWidth: true }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.space.s
            ComboBox {
                objectName: "screenshotInterval"
                model: view.live.intervals
                currentIndex: view.live.intervalIndex
                enabled: view.live.device !== ""
                onActivated: index => view.live.setIntervalIndex(index)
                ToolTip.visible: hovered
                ToolTip.delay: Theme.tipDelay
                ToolTip.text: "How often to take a screenshot of the plate. A screenshot keeps the plate busy for a moment; "
                              + "one is also taken shortly after a deploy, Restore plate, Live preview or a page change."
            }
            // when the image was taken, why there is none, or that one is taken now; an error can be long
            Label {
                objectName: "screenshotStatus"
                Layout.fillWidth: true
                text: view.live.status.text
                color: view.live.status.error ? Theme.colors.error : Theme.colors.text_muted
                font.pointSize: Theme.fontSize.caption
                wrapMode: Text.Wrap
                maximumLineCount: 3
                elide: Text.ElideRight
            }
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: Theme.controlHeight * 3

            ScreenImage {
                objectName: "screenImage"
                anchors.fill: parent
                visible: view.live.hasImage
                image: view.live.image
                // a new screenshot fades in over the old one
                opacity: view.live.status.running ? Theme.disabledOpacity : 1
                Behavior on opacity { NumberFade {} }
            }
            Label {
                objectName: "screenPlaceholder"
                visible: !view.live.hasImage
                anchors.fill: parent
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                wrapMode: Text.Wrap
                text: view.live.placeholder
                color: Theme.colors.text_muted
            }
        }
    }
}

// The center of the window, between the tool windows: the tabs (`TabsBar`), the banner of files that changed on disk
// while the draft has changes (`app.tabs.diskChanges`), the error of the active editor (`app.tabs.editor.error`, e.g.
// sending to the plate failed, with Retry), and below them the preview of the active tab, or what `app.tabs.message`
// says instead (loading, an error, no devices, choose one). The preview is the QML its part provides
// (`toolWindows.provide_center`, `centerSource`): this file needs no change for it.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Item {
    id: center
    required property QtObject app
    readonly property QtObject tabs: app.tabs
    readonly property QtObject editor: tabs.editor
    readonly property bool showsMessage: tabs.message.kind !== ""

    objectName: "centerArea"

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        TabsBar {
            Layout.fillWidth: true
            app: center.app
        }

        BannerReveal {
            Layout.fillWidth: true
            Layout.margins: shown ? Theme.space.s : 0
            Layout.bottomMargin: 0
            bannerName: "diskChangesBanner"
            shown: center.tabs.diskChanges.shown
            tone: "warn"
            text: center.tabs.diskChanges.text
            Row {
                spacing: Theme.space.xs
                Button {
                    objectName: "diskChanges_reload"
                    text: "Reload from disk"
                    onClicked: center.tabs.diskChanges.reload()
                }
                Button {
                    objectName: "diskChanges_keep"
                    text: "Keep my changes"
                    onClicked: center.tabs.diskChanges.keep()
                }
            }
        }

        BannerReveal {
            Layout.fillWidth: true
            Layout.margins: shown ? Theme.space.s : 0
            Layout.bottomMargin: 0
            bannerName: "editorErrorBanner"
            shown: center.editor.error.text !== ""
            tone: "bad"
            text: center.editor.error.text
            Row {
                spacing: Theme.space.xs
                Button {
                    objectName: "editorError_retry"
                    visible: center.editor.error.canRetry
                    text: "Retry"
                    icon.source: "image://icon/refresh"
                    onClicked: center.editor.retryError()
                }
                IconButton {
                    objectName: "editorError_dismiss"
                    iconName: "close"
                    tip: "Dismiss"
                    onClicked: center.editor.dismissError()
                }
            }
        }

        Item {
            id: body
            Layout.fillWidth: true
            Layout.fillHeight: true

            KeptLoader {
                id: preview
                objectName: "centerPreview"
                area: body
                visible: !center.showsMessage
                source: center.app.toolWindows.centerSource
                properties: ({app: center.app})
                sourceComponent: placeholder
            }
            CenterMessage {
                anchors.fill: parent
                visible: center.showsMessage
                tabs: center.tabs
            }
        }
    }

    // until the preview provides its view
    Component {
        id: placeholder
        PartPlaceholder {
            app: center.app
            part: "preview"
            icon: "tablet-dashboard"
            text: "The preview comes here"
        }
    }
}

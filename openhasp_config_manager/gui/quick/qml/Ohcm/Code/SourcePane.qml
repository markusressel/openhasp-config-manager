// The source of the Code view: the find bar, the tabs of the open files, the banner of a file that changed on disk while it
// has changes here, the editor of the current file and a status line (Ln, Col, the language, the problems). An editor is
// made when its tab first shows and kept while the tab is open, so switching tabs loads nothing again.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

FocusScope {
    id: pane
    required property QtObject app
    readonly property QtObject code: app.code
    // the text of the editor that shows (for the usages card), null without one
    property Item currentText: null

    objectName: "sourcePane"

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Reveal {
            Layout.fillWidth: true
            shown: pane.code.find.open
            content: FindBar {
                width: parent.width
                code: pane.code
            }
        }
        FileTabs {
            Layout.fillWidth: true
            visible: pane.code.hasFiles
            code: pane.code
        }
        Column {
            Layout.fillWidth: true
            Layout.margins: pane.code.banner.shown ? Theme.space.xs : 0
            BannerReveal {
                width: parent.width
                bannerName: "diskBanner"
                shown: pane.code.banner.shown
                tone: "warn"
                text: pane.code.banner.text
                Row {
                    spacing: Theme.space.xs
                    Button {
                        objectName: "reloadFromDisk"
                        text: "Reload from disk"
                        onClicked: pane.code.reloadCurrent()
                    }
                    Button {
                        objectName: "keepMine"
                        text: "Keep my version"
                        onClicked: pane.code.keepCurrent()
                    }
                }
            }
        }

        Item {
            id: area
            Layout.fillWidth: true
            Layout.fillHeight: true

            Label {
                objectName: "codePlaceholder"
                visible: !pane.code.hasFiles
                anchors.centerIn: parent
                width: parent.width - 2 * Theme.space.l
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                text: pane.code.placeholder
                color: Theme.colors.text_muted
            }

            Repeater {
                model: pane.code.files
                delegate: FocusScope {
                    id: tab
                    required property string key
                    required property var row
                    readonly property bool current: row.current
                    // made once it first shows, kept after
                    property bool made: current

                    anchors.fill: parent
                    visible: current
                    focus: current
                    onCurrentChanged: {
                        if (current) made = true
                        if (current && loader.item) pane.currentText = loader.item.edit
                    }

                    Loader {
                        id: loader
                        anchors.fill: parent
                        active: tab.made
                        focus: true
                        sourceComponent: FileEditorView {
                            app: pane.app
                            editor: pane.code.editorOf(tab.key)
                            focus: true
                        }
                        onLoaded: {
                            if (tab.current) pane.currentText = item.edit
                            if (tab.wantsFocus) item.focusText()
                            tab.wantsFocus = false
                        }
                    }
                    property bool wantsFocus: false
                    Connections {
                        target: pane.code
                        function onFocusRequested(key) {
                            if (key !== tab.key) return
                            if (loader.item) loader.item.focusText()
                            else tab.wantsFocus = true
                        }
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: Math.ceil(status.implicitHeight) + 2 * Theme.space.xxs
            visible: pane.code.hasFiles
            color: Theme.colors.surface
            Label {
                id: status
                objectName: "codeStatus"
                anchors { verticalCenter: parent.verticalCenter; left: parent.left; leftMargin: Theme.space.s
                          right: parent.right; rightMargin: Theme.space.s }
                text: pane.code.status
                elide: Text.ElideRight
                color: Theme.colors.text_muted
                font.pointSize: Theme.fontSize.caption
            }
        }
    }

    UsagesPopover {
        code: pane.code
        textItem: pane.currentText
    }
}

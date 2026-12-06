// The Properties view: the inspector of the selected objects (`app.properties.inspector`, see properties/inspector.py).
// The header (name, type, file), the notices (an included object, a position that can't be dragged), the rows of the
// properties and the `!include`, then the buttons. The rows are a `KeyedListModel`: a row that stays keeps its field, so
// typing goes on while the draft changes around it.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls
import Ohcm.Window

PartScope {
    id: root
    part: "properties"
    readonly property QtObject inspector: app.properties.inspector
    readonly property var view: inspector.view
    // the column of the names of the properties
    readonly property int labelWidth: Math.round(Math.max(Theme.controlHeight * 2.5, Math.min(width * 0.38, Theme.controlHeight * 5)))

    implicitWidth: Theme.size.dialogWidth
    implicitHeight: Theme.controlHeight * 10

    // the field with the focus scrolls into view (Tab through the rows)
    Connections {
        target: root.Window.window
        function onActiveFocusItemChanged() {
            const item = root.Window.window ? root.Window.window.activeFocusItem : null
            if (item && root.contains(root.mapFromItem(item, 0, 0)) && scroll.contentItem.contains(scroll.contentItem.mapFromItem(item, 0, 0)))
                scroll.reveal(item, Theme.space.s)
        }
    }

    Label {
        objectName: "properties_hint"
        visible: root.view.kind === "none"
        x: Theme.space.m
        y: Theme.space.l
        width: root.width - 2 * Theme.space.m
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        color: Theme.colors.text_muted
        text: root.view.hint
    }

    SmoothScroll {
        id: scroll
        objectName: "properties_scroll"
        anchors.fill: parent
        visible: root.view.kind !== "none"
        contentHeight: content.height + endRoom
        lineHeight: Theme.controlHeight

        Column {
            id: content
            x: Theme.space.m
            y: Theme.space.m
            width: scroll.width - 2 * Theme.space.m
            spacing: Theme.space.s

            Label {
                objectName: "properties_multi"
                visible: root.view.kind === "multi"
                width: parent.width
                topPadding: Theme.space.s
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                color: Theme.colors.text_muted
                text: root.view.hint
            }

            ObjectHeader {
                width: parent.width
                visible: root.view.kind === "object"
                view: root.view
            }

            Reveal {
                width: parent.width
                shown: root.view.readOnly.shown
                Notice {
                    objectName: "properties_readOnly"
                    width: parent.width
                    text: root.view.readOnly.text
                    Flow {
                        width: parent.width
                        spacing: Theme.space.xs
                        Button {
                            objectName: "properties_editPart"
                            text: "Edit the part"
                            icon.source: "image://icon/puzzle-edit-outline"
                            ToolTip.visible: hovered
                            ToolTip.text: "Edit the objects of the part on the page, in this instance: every instance follows"
                            onClicked: root.inspector.editPart()
                        }
                        Button {
                            objectName: "properties_openPart"
                            text: "Open the part"
                            icon.source: "image://icon/file-document-edit-outline"
                            ToolTip.visible: hovered
                            ToolTip.text: "Show the object in the file it is written in, where every instance of the part changes with it"
                            onClicked: root.inspector.openPart()
                        }
                        Button {
                            objectName: "properties_openInclude"
                            text: "Go to the !include"
                            icon.source: "image://icon/file-code-outline"
                            ToolTip.visible: hovered
                            ToolTip.text: "Show the directive that includes the part, with its vars"
                            onClicked: root.inspector.openInclude()
                        }
                    }
                }
            }

            Reveal {
                width: parent.width
                shown: root.view.locked.shown
                Notice {
                    objectName: "properties_locked"
                    width: parent.width
                    text: root.view.locked.text
                    Button {
                        objectName: "properties_usePixels"
                        text: "Use pixels for x/y"
                        icon.source: "image://icon/lock-open-variant-outline"
                        ToolTip.visible: hovered
                        ToolTip.text: "Replace the templates and percentages in x and y with the pixels they show now, so the object can be moved.\nOther objects that use the same variables don't follow it anymore."
                        onClicked: root.inspector.usePixels()
                    }
                }
            }

            Repeater {
                model: root.inspector.rows
                InspectorRow {
                    width: content.width
                    inspector: root.inspector
                    labelWidth: root.labelWidth
                    help: helpCard
                }
            }

            Flow {
                objectName: "properties_buttons"
                width: parent.width
                topPadding: Theme.space.s
                spacing: Theme.space.xs
                Button {
                    objectName: "properties_resetAll"
                    visible: root.view.kind === "object" && root.view.canDuplicate
                    enabled: root.view.canResetAll
                    text: "Reset All Changes"
                    icon.source: "image://icon/history"
                    ToolTip.visible: hovered
                    ToolTip.text: "Restore the object as it was when it was selected"
                    onClicked: root.inspector.resetAll()
                }
                Button {
                    objectName: "properties_duplicate"
                    visible: root.view.canDuplicate
                    text: "Duplicate Object"
                    icon.source: "image://icon/content-duplicate"
                    ToolTip.visible: hovered
                    ToolTip.text: "Duplicate the object (Ctrl+D)"
                    onClicked: root.inspector.duplicate()
                }
                Button {
                    objectName: "properties_remove"
                    visible: root.view.canRemove
                    text: root.view.removeText
                    icon.source: "image://icon/delete"
                    icon.color: Theme.colors.error
                    ToolTip.visible: hovered
                    ToolTip.text: "Remove from the page (Del)"
                    onClicked: root.inspector.remove()
                }
            }
        }
    }

    HelpPopup {
        id: helpCard
        inspector: root.inspector
        view: root
    }

    // the header of one object: its name, its type, the file it is written in
    component ObjectHeader: Column {
        id: header
        property var view
        spacing: Theme.space.xs
        Row {
            spacing: Theme.space.s
            Label {
                objectName: "properties_name"
                text: header.view.name
                font.pointSize: Theme.fontSize.section
                font.bold: true
                anchors.verticalCenter: parent.verticalCenter
            }
            Chip {
                objectName: "properties_type"
                text: header.view.type
                anchors.verticalCenter: parent.verticalCenter
                HoverTip { text: "The type of the object" }
            }
        }
        RowLayout {
            width: parent.width
            spacing: Theme.space.xs
            Icon {
                Layout.alignment: Qt.AlignTop
                name: "file-document-outline"
                color: Theme.colors.text_muted
            }
            TextEdit {
                objectName: "properties_location"
                Layout.fillWidth: true
                readOnly: true
                selectByMouse: true
                wrapMode: Text.WrapAnywhere
                color: Theme.colors.text_muted
                selectionColor: Theme.colors.accent
                selectedTextColor: Theme.colors.on_accent
                font.pointSize: Theme.fontSize.caption
                text: header.view.location
            }
            Chip {
                objectName: "properties_badge"
                Layout.alignment: Qt.AlignTop
                visible: header.view.badge !== ""
                text: header.view.badge
                hue: Theme.colors.warning
                HoverTip { text: header.view.badgeTip }
            }
        }
        Divider { width: parent.width }
    }

    // a note about the object, with what can be done about it
    component Notice: Card {
        id: notice
        property string text
        padding: Theme.space.s
        RowLayout {
            width: parent.width
            spacing: Theme.space.s
            Icon {
                Layout.alignment: Qt.AlignTop
                name: "information-outline"
                color: Theme.colors.accent
            }
            Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: notice.text
            }
        }
    }
}

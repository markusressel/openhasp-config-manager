// A menu inside the window (a popover): groups of entries under a title each, an entry with its icon, its text and a
// line under it that says what it does (rich text that names theme colors as `@error`). An entry with `children` opens
// them under it instead of acting (`opens`); one that is not `enabled` is dimmed. `sections` is
// `[{title, items: [{action, text, icon, detail, enabled, opens, children}]}]`, each entry complete (`menu_item`); `triggered(action)` says which one was picked,
// and the menu closes. The page opens it from its button (`open()`) and fills `sections` in `aboutToShow`. Its entries
// are built when it first opens.
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.impl
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Popover {
    id: menu
    property var sections: []
    signal triggered(string action)

    preferredWidth: Theme.size.actionMenuWidth

    content: Flickable {
        id: scroll
        // An item that opens (the devices) stays in view. It waits for the end of the event: the item has its new height
        // only after the layout ran, and the bottom of an item that is still growing would be too high.
        function keep(item) {
            Qt.callLater(() => {
                const bottom = item.mapToItem(column, 0, item.height).y
                if (bottom > contentY + height) contentY = Math.min(column.height - height, bottom - height)
            })
        }
        implicitHeight: Math.min(column.height, Theme.size.actionMenuHeight)
        contentHeight: column.height
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { }

        Column {
            id: column
            width: scroll.width
            spacing: Theme.space.xs

            Repeater {
                model: menu.sections
                Column {
                    id: group
                    required property var modelData
                    width: column.width
                    Label {
                        text: group.modelData.title
                        font.bold: true
                        font.pointSize: Theme.fontSize.caption
                        color: Theme.colors.text_muted
                        topPadding: Theme.space.xs
                        bottomPadding: Theme.space.xs
                        leftPadding: Theme.space.s
                    }
                    Repeater {
                        model: group.modelData.items
                        Column {
                            id: entry
                            required property var modelData
                            property bool open: false
                            readonly property bool enabledItem: modelData.enabled
                            width: group.width
                            // the tests find an entry by its action, or by its text while it has none
                            objectName: "menu_" + (modelData.action !== "" ? modelData.action : modelData.text)

                            ItemDelegate {
                                id: delegate
                                width: parent.width
                                enabled: entry.enabledItem
                                padding: Theme.space.s
                                onClicked: {
                                    if (entry.modelData.opens) {
                                        entry.open = !entry.open
                                    } else {
                                        menu.close()
                                        menu.triggered(entry.modelData.action)
                                    }
                                }
                                contentItem: RowLayout {
                                    spacing: Theme.space.s
                                    Icon {
                                        visible: true  // keeps its place while the item has no icon
                                        name: entry.modelData.icon
                                        size: Theme.iconSize.large
                                        color: Theme.colors.accent
                                        Layout.alignment: Qt.AlignTop
                                    }
                                    TitleDetail {
                                        Layout.fillWidth: true
                                        title: entry.modelData.text
                                        elide: Text.ElideRight
                                        titleColor: entry.enabledItem ? Theme.colors.text : Theme.colors.text_muted
                                        detail: entry.modelData.detail
                                    }
                                    Icon {
                                        visible: entry.modelData.opens
                                        name: "chevron-down"
                                        size: Theme.iconSize.large
                                        color: Theme.colors.text_muted
                                        rotation: entry.open ? 180 : 0
                                        Behavior on rotation { ResizeAnimation {} }
                                        Layout.alignment: Qt.AlignTop
                                    }
                                }
                            }
                            Reveal {
                                id: submenu
                                width: parent.width
                                shown: entry.open && entry.modelData.opens
                                onHeightChanged: if (entry.open) scroll.keep(submenu)
                                Column {
                                    width: parent.width
                                    leftPadding: Theme.space.l
                                    Repeater {
                                        model: entry.modelData.children
                                        ItemDelegate {
                                            required property var modelData
                                            objectName: "menu_" + modelData.action
                                            width: parent.width - Theme.space.l
                                            padding: Theme.space.s
                                            onClicked: {
                                                menu.close()
                                                menu.triggered(modelData.action)
                                            }
                                            contentItem: TitleDetail {
                                                title: modelData.text
                                                elide: Text.ElideRight
                                                detail: modelData.detail
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

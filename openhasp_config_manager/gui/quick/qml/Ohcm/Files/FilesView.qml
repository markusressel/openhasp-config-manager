// The Files view (`app.files`, see files/backend.py): the legend (from the button in the header), the tree of the files of
// the device of the active tab, and Save, Revert and Deploy below it.
//
// The tree: a click selects a row (its objects are highlighted in the preview), a double click or Enter opens a file as
// text or opens and closes a folder, the right button or the Menu key opens the context menu. Up and Down move, Left and
// Right close and open folders, F2 renames, Delete deletes, letters jump to a row by its name.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls
import Ohcm.Window

PartScope {
    id: view
    readonly property QtObject files: app.files

    part: "files"
    implicitHeight: Theme.controlHeight * 6

    function openMenu(key, item, x, y) {
        while (contextMenu.count > 0)
            contextMenu.removeItem(contextMenu.itemAt(0))
        for (const entry of view.files.menu(key)) {
            if (entry.separator) {
                contextMenu.addItem(menuSeparator.createObject(view))
                continue
            }
            contextMenu.addItem(menuItem.createObject(view, {
                entryAction: entry.action,
                text: entry.text,
                "icon.source": "image://icon/" + entry.icon,
                enabled: entry.enabled,
                description: entry.reason,
                checkable: entry.checkable,
                checked: entry.checked,
                shortcutText: entry.keys,
            }))
        }
        contextMenu.key = key
        contextMenu.popup(item, Math.round(x), Math.round(y))
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Reveal {
            Layout.fillWidth: true
            shown: view.files.legendShown
            // at most half of the view, so the tree stays in sight: the rest scrolls
            Flickable {
                height: Math.min(Math.ceil(legend.implicitHeight), Math.round(view.height / 2))
                contentHeight: Math.ceil(legend.implicitHeight)
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}
                FilesLegend {
                    id: legend
                    // room for the scroll bar
                    width: parent.width - Theme.space.s
                    files: view.files
                }
            }
        }

        Reveal {
            Layout.fillWidth: true
            shown: view.files.hint !== ""
            Label {
                objectName: "filesHint"
                padding: Theme.space.s
                text: view.files.hint
                wrapMode: Text.Wrap
                color: Theme.colors.text_muted
            }
        }

        ListView {
            id: tree
            objectName: "fileTree"
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: Theme.space.xxs
            clip: true
            focus: true
            activeFocusOnTab: true
            boundsBehavior: Flickable.StopAtBounds
            keyNavigationEnabled: false
            model: view.files.rows
            currentIndex: view.files.currentIndex
            onCurrentIndexChanged: if (currentIndex >= 0) positionViewAtIndex(currentIndex, ListView.Contain)
            ScrollBar.vertical: ScrollBar {}

            add: GrowTransition {}
            remove: FadeOutTransition {}
            displaced: SlideTransition {}

            function current() { return view.files.current }
            function select(key) { if (key !== "") view.files.select(key) }
            // the rows a page up or down moves: those that show, less one that stays in view
            function pageRows() {
                const rowHeight = currentItem ? currentItem.height : Theme.controlHeight
                return Math.max(1, Math.floor(height / rowHeight) - 1)
            }

            Keys.onShortcutOverride: event => event.accepted = event.key === Qt.Key_Delete || event.key === Qt.Key_F2
            Keys.onPressed: event => {
                const key = current()
                switch (event.key) {
                case Qt.Key_Up: view.files.selectAt(Math.max(0, currentIndex - 1)); break
                case Qt.Key_Down: view.files.selectAt(currentIndex + 1); break
                case Qt.Key_PageUp: view.files.selectAt(Math.max(0, currentIndex - pageRows())); break
                case Qt.Key_PageDown: view.files.selectAt(Math.min(count - 1, currentIndex + pageRows())); break
                case Qt.Key_Home: view.files.selectAt(0); break
                case Qt.Key_End: view.files.selectAt(count - 1); break
                case Qt.Key_Left: select(view.files.stepOut(key)); break
                case Qt.Key_Right: select(view.files.stepIn(key)); break
                case Qt.Key_Return:
                case Qt.Key_Enter: view.files.activate(key); break
                case Qt.Key_F2: view.files.rename(key); break
                case Qt.Key_Delete: view.files.remove(key); break
                case Qt.Key_Menu:
                    if (currentItem) view.openMenu(key, currentItem, currentItem.width / 2, currentItem.height / 2)
                    break
                default:
                    if (event.key === Qt.Key_F10 && (event.modifiers & Qt.ShiftModifier)) {
                        if (currentItem) view.openMenu(key, currentItem, currentItem.width / 2, currentItem.height / 2)
                    } else if (event.text !== "" && event.text.trim() !== ""
                               && !(event.modifiers & (Qt.ControlModifier | Qt.AltModifier))) {
                        select(view.files.typeAhead(event.text))
                    } else {
                        return
                    }
                }
                event.accepted = true
            }

            delegate: FileRow {
                id: delegate
                required property string key
                required property int index
                objectName: "fileRow_" + row.name
                width: ListView.view.width - Theme.space.xs
                selected: view.files.current === key
                hovered: mouse.containsMouse

                MouseArea {
                    id: mouse
                    anchors.fill: parent
                    // a click on the chevron of a folder opens or closes it (a double click once)
                    function onChevron(mouseEvent) {
                        return delegate.row.folder && mouseEvent.button === Qt.LeftButton && mouseEvent.x < delegate.chevronEnd
                    }
                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                    hoverEnabled: true
                    onPressed: tree.forceActiveFocus(Qt.MouseFocusReason)
                    onClicked: mouseEvent => {
                        view.files.select(delegate.key)
                        if (mouseEvent.button === Qt.RightButton)
                            view.openMenu(delegate.key, delegate, mouseEvent.x, mouseEvent.y)
                        else if (onChevron(mouseEvent))
                            view.files.setExpanded(delegate.key, !delegate.row.expanded)
                    }
                    onDoubleClicked: mouseEvent => {
                        if (mouseEvent.button === Qt.LeftButton && !onChevron(mouseEvent))
                            view.files.activate(delegate.key)
                    }
                }
                HoverTip {
                    text: delegate.row.tip
                }
            }
        }

        Divider { Layout.fillWidth: true }

        RowLayout {
            id: fileButtons
            objectName: "fileButtons"
            // only the icons (their tooltips say what they do) while the labels don't fit, instead of "S..."
            readonly property bool compact: width < Math.ceil(fullButtons.implicitWidth)
            Layout.fillWidth: true
            Layout.margins: Theme.space.s
            spacing: Theme.space.s
            Repeater {
                model: view.files.buttons
                Button {
                    required property var modelData
                    objectName: "fileButton_" + modelData.id
                    Layout.fillWidth: true
                    text: modelData.text
                    display: fileButtons.compact ? AbstractButton.IconOnly : AbstractButton.TextBesideIcon
                    // without labels the padding is small, so the icon keeps its size in a narrow side (or a large UI scale)
                    horizontalPadding: fileButtons.compact ? Theme.space.xs : Theme.space.m
                    icon.source: "image://icon/" + modelData.icon
                    enabled: view.app.commands.enabledMap[modelData.id] === true
                    onClicked: view.app.commands.trigger(modelData.id)
                    ToolTip.visible: hovered
                    // without its label the tooltip names the button
                    ToolTip.text: fileButtons.compact ? modelData.text + ": " + modelData.tip : modelData.tip
                }
            }
            // the buttons with their labels, never shown (a layout leaves out what is hidden): the width they need
            Row {
                id: fullButtons
                visible: false
                spacing: fileButtons.spacing
                Repeater {
                    model: view.files.buttons
                    Button {
                        required property var modelData
                        text: modelData.text
                        icon.source: "image://icon/" + modelData.icon
                    }
                }
            }
        }
    }

    Menu {
        id: contextMenu
        objectName: "fileMenu"
        property string key: ""
        // before it fades out: a question of the entry has the focus by the time `closed` comes
        onAboutToHide: tree.forceActiveFocus()
    }
    Component {
        id: menuItem
        MenuItem {
            property string entryAction: ""
            objectName: "fileMenu_" + entryAction
            // A file operation asks and waits for the answer: the menu closes first, so it doesn't stay over the question
            onTriggered: {
                const action = entryAction
                const key = contextMenu.key
                contextMenu.close()
                Qt.callLater(() => view.files.act(action, key))
            }
        }
    }
    Component {
        id: menuSeparator
        MenuSeparator {}
    }

    Connections {
        target: view.files
        function onRevealRequested(key) {
            if (tree.currentIndex >= 0)
                tree.positionViewAtIndex(tree.currentIndex, ListView.Contain)
        }
    }
}

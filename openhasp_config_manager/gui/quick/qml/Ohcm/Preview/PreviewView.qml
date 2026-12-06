// The preview, the center of the window: the plate of the active tab (`PlateCanvas`, painted by `app.preview.view`), the
// bar of a part tab above it, the object types to add at its left in Edit mode, and the bars that float on it: the
// editing actions (top right), the problems of the page (bottom left), the pages (bottom center) and the zoom (bottom
// right). Fitting the plate keeps the rows of the bars free (`topMargin`, `bottomMargin` of the canvas).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls
import Ohcm.Window
import Ohcm.PreviewItems

PartScope {
    id: root
    readonly property QtObject preview: app.preview
    readonly property QtObject editor: app.tabs.editor
    readonly property QtObject view: preview.view
    readonly property QtObject commands: app.commands
    readonly property bool hasSession: editor.hasSession

    part: "preview"

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // the object types to add, in Edit mode: it slides in from the left, built when it first shows
        Item {
            id: pickerSlot
            readonly property bool shown: root.editor.editMode
            Layout.fillHeight: true
            Layout.preferredWidth: shown && pickerLoader.item ? pickerLoader.item.implicitWidth : 0
            Behavior on Layout.preferredWidth { ResizeAnimation {} }
            clip: true
            visible: Layout.preferredWidth > 0 || shown

            Loader {
                id: pickerLoader
                active: false
                height: parent.height
                Binding on active { when: pickerSlot.shown; value: true; restoreMode: Binding.RestoreNone }
                sourceComponent: WidgetPicker {
                    preview: root.preview
                    compact: root.width < Theme.size.dialogWidth * 2
                }
            }
        }
        Divider {
            vertical: true
            visible: pickerSlot.visible
            Layout.fillHeight: true
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            Reveal {
                Layout.fillWidth: true
                shown: root.editor.partBar.shown
                PartModeBar {
                    editor: root.editor
                    preview: root.preview
                }
            }

            Item {
                id: stage
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true

                readonly property int margin: Theme.space.s
                // the buttons of the edit bar show their text where the stage has room for it
                readonly property bool roomy: width >= Theme.size.dialogWidth * 3 / 4
                // the top of the lowest row of bars at the bottom (the page bar goes above the zoom bar without room)
                readonly property real bottomRowTop: Math.min(zoomBar.y, problems.shown ? problems.y : height, pageBar.y)

                PlateCanvas {
                    id: canvas
                    objectName: "plateCanvas"
                    anchors.fill: parent
                    focus: true
                    view: root.view
                    canvasColor: Theme.colors.canvas
                    selectionColor: Theme.colors.selection
                    topMargin: Math.round(editBar.y + editBar.height)
                    bottomMargin: Math.round(stage.height - stage.bottomRowTop)
                    Accessible.role: Accessible.Graphic
                    Accessible.name: "The plate, page " + root.editor.pageLabel
                }

                // the "Add object" button of an empty page, on the plate below its hint
                Button {
                    objectName: "previewAddObject"
                    visible: root.editor.emptyHint.addButton && root.preview.canAdd
                    text: "Add object"
                    icon.source: "image://icon/plus"
                    x: Math.round(root.view.plateRect.x + (root.view.plateRect.width - width) / 2)
                    y: Math.round(root.view.plateRect.y + root.view.plateRect.height * 0.7)
                    onClicked: root.preview.addObject("label")
                }

                ObjectMessage {
                    message: root.view.message
                    area: stage
                }

                FloatingBar {
                    id: editBar
                    objectName: "previewEditBar"
                    x: stage.width - width - stage.margin
                    y: stage.margin
                    visible: root.hasSession

                    CommandButton {
                        commands: root.commands
                        command: "reset_interactions"
                        visible: !root.editor.editMode
                        iconName: "restore"
                        text: "Reset"
                        showText: stage.roomy
                        tip: "Put the objects back as the files say: what touching them changed (toggles, values, open lists, closed message boxes) is forgotten"
                    }
                    CommandButton {
                        commands: root.commands
                        command: "edit_mode"
                        iconName: "pencil"
                        text: "Edit"
                        showText: stage.roomy
                        tip: "On: select, move and change objects. Off: interact with the page like on the plate (Ctrl+E)"
                    }
                    CommandButton {
                        commands: root.commands
                        command: "snap"
                        iconName: "grid"
                        text: "Snap"
                        showText: stage.roomy
                        tip: "Snap to the grid and to other objects (hold Alt to move freely) (Ctrl+G)"
                    }
                    Divider { vertical: true; height: Theme.controlHeight }
                    CommandButton {
                        commands: root.commands
                        command: "undo"
                        iconName: "undo"
                        tip: root.editor.undoAction.tip
                    }
                    CommandButton {
                        commands: root.commands
                        command: "redo"
                        iconName: "redo"
                        tip: root.editor.redoAction.tip
                    }
                    Divider { vertical: true; height: Theme.controlHeight }
                    CommandButton {
                        commands: root.commands
                        command: "duplicate"
                        iconName: "content-duplicate"
                        tip: "Duplicate the selected objects (Ctrl+D)"
                    }
                    CommandButton {
                        commands: root.commands
                        command: "remove"
                        iconName: "delete"
                        tip: "Remove the selected objects (Del)"
                    }
                }

                ProblemsPanel {
                    id: problems
                    readonly property bool shown: root.hasSession && root.preview.problems.count > 0
                    preview: root.preview
                    x: stage.margin
                    // above the zoom bar where the stage has no room for both in a row (the zoom bar would cover it)
                    y: x + width + stage.margin > zoomBar.x ? zoomBar.y - height - stage.margin
                                                            : stage.height - height - stage.margin
                    visible: opacity > 0
                    opacity: shown ? 1 : 0
                    Behavior on opacity { NumberFade {} }
                }

                FloatingBar {
                    id: zoomBar
                    objectName: "previewZoomBar"
                    x: stage.width - width - stage.margin
                    y: stage.height - height - stage.margin
                    visible: root.hasSession

                    CommandButton {
                        commands: root.commands
                        command: "zoom.out"
                        iconName: "magnify-minus-outline"
                        tip: "Zoom out (Ctrl+-)"
                    }
                    Slider {
                        objectName: "previewZoomSlider"
                        anchors.verticalCenter: parent.verticalCenter
                        width: Theme.size.sliderLength * 3 / 4
                        from: 0
                        to: 100
                        value: root.view.zoomSlider
                        enabled: root.hasSession
                        focusPolicy: Qt.TabFocus
                        onMoved: root.preview.setZoomSlider(value)
                        ToolTip.visible: hovered || pressed
                        ToolTip.text: "Zoom of the preview: " + root.view.zoomText
                    }
                    CommandButton {
                        commands: root.commands
                        command: "zoom.in"
                        iconName: "magnify-plus-outline"
                        tip: "Zoom in (Ctrl++)"
                    }
                    CommandButton {
                        commands: root.commands
                        command: "zoom.fit"
                        iconName: "fit-to-screen-outline"
                        tip: "Fit to window: keep the whole plate in view as the window changes its size (Ctrl+0)"
                    }
                }

                FloatingBar {
                    id: pageBar
                    objectName: "previewPageBar"
                    readonly property real leftEdge: problems.shown ? problems.x + problems.width + stage.margin : stage.margin
                    readonly property real besideX: Math.min(Math.round((stage.width - width) / 2), zoomBar.x - stage.margin - width)
                    readonly property bool above: besideX < leftEdge
                    x: above ? Math.max(stage.margin, Math.round((stage.width - width) / 2)) : besideX
                    y: above ? Math.min(zoomBar.y, problems.shown ? problems.y : stage.height) - stage.margin - height
                             : stage.height - height - stage.margin
                    visible: root.hasSession

                    CommandButton {
                        commands: root.commands
                        command: "page.previous"
                        iconName: "chevron-left"
                        tip: "Previous page (Alt+Left, PgUp)"
                    }
                    ComboBox {
                        id: pageChoice
                        objectName: "previewPageChoice"
                        anchors.verticalCenter: parent.verticalCenter
                        implicitContentWidthPolicy: ComboBox.WidestText
                        model: root.editor.pageChoices
                        textRole: "label"
                        focusPolicy: Qt.TabFocus
                        currentIndex: {
                            const choices = root.editor.pageChoices
                            for (let i = 0; i < choices.length; i++)
                                if (choices[i].page === root.editor.page)
                                    return i
                            return -1
                        }
                        onActivated: index => root.editor.goToPage(root.editor.pageChoices[index].page)
                        ToolTip.visible: hovered && !popup.visible
                        ToolTip.text: "Page"
                    }
                    CommandButton {
                        commands: root.commands
                        command: "page.next"
                        iconName: "chevron-right"
                        tip: "Next page (Alt+Right, PgDown)"
                    }

                    footer: PageSegments {
                        editor: root.editor
                    }
                }
            }
        }
    }
}

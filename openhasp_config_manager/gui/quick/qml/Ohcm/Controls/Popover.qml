// Details a click away, inside the window: a card under (or over, where there is no room) its `anchor`, that fades and
// grows in. Escape or a press outside closes it; the focus goes back to the anchor then, unless it went elsewhere.
// The anchor is its parent. A press on the anchor doesn't close the popover itself: the anchor opens and closes it with
// `toggle()`. Otherwise the press would close it and the click that follows would open it again.
// What it shows is its children (built with it) or `content`: a component built when it first opens and kept after, so a
// popover that is never opened costs nothing. Ids inside `content` can't be reached from outside it (`contentBody` can).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm

Popup {
    id: popover
    property Item anchor: null
    property string title: ""
    default property alias body: column.data
    // built when the popover first opens, below its children
    property Component content: null
    // the item of `content` once it is built
    readonly property Item contentBody: bodyLoader.item
    property bool built: false
    // buttons at the right of the title, e.g. one that reads again what the popover shows
    property alias titleActions: titleActions.data
    property real preferredWidth: Theme.size.popoverWidth

    // the window's layer of popups, which the place is worked out in
    readonly property Item stage: Overlay.overlay
    parent: anchor ? anchor : stage
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside | Popup.CloseOnPressOutsideParent
    padding: Theme.space.m
    width: Math.min(preferredWidth, stage ? stage.width - 2 * Theme.space.s : preferredWidth)

    onAboutToShow: built = true

    function toggle() {
        if (visible)
            close()
        else
            open()
    }

    // Where the anchor is, in the stage. The place is taken when the popover opens: `mapToItem` doesn't tell when the
    // anchor moves, so the binding reads `visible` (the dependency that makes it work it out again) and the popover
    // stays where it was opened while it is open.
    readonly property point where: {
        void popover.visible
        return anchor && stage ? anchor.mapToItem(stage, 0, 0) : Qt.point(0, 0)
    }
    readonly property bool below: !stage || !anchor || where.y + anchor.height + implicitHeight + Theme.space.s <= stage.height
    // in the stage, then from the anchor (the parent)
    readonly property real stageX: stage ? Math.max(Theme.space.s, Math.min(where.x, stage.width - width - Theme.space.s)) : 0
    readonly property real stageY: !anchor ? 0 : below ? where.y + anchor.height + Theme.space.xs
        : Math.max(Theme.space.s, where.y - implicitHeight - Theme.space.xs)
    x: stageX - where.x
    y: stageY - where.y
    transformOrigin: below ? Item.Top : Item.Bottom

    onClosed: {
        const window = anchor ? anchor.Window.window : null
        if (anchor && window && (!window.activeFocusItem || window.activeFocusItem === window.contentItem
                                  || popover.contentItem.contains(popover.contentItem.mapFromItem(window.activeFocusItem, 0, 0))))
            anchor.forceActiveFocus()
    }

    ColumnLayout {
        id: column
        width: popover.availableWidth
        spacing: Theme.space.s
        RowLayout {
            objectName: "popover_title"
            visible: popover.title !== "" || titleActions.children.length > 0
            Layout.fillWidth: true
            spacing: Theme.space.s
            Label {
                text: popover.title
                font.bold: true
                font.pointSize: Theme.fontSize.section
                Layout.fillWidth: true
            }
            Row {
                id: titleActions
                spacing: Theme.space.xs
            }
        }
        Loader {
            id: bodyLoader
            objectName: "popover_content"
            Layout.fillWidth: true
            active: popover.built && popover.content !== null
            visible: active
            sourceComponent: popover.content
        }
    }
}

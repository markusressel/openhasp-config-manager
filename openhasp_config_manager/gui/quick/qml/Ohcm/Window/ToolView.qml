// A tool window (`key` is its name, `row` its row of `toolWindows.views`): its header and its content, the QML a part
// provides (`row.source`, its root gets the `app`), or a placeholder until it does. Made once and kept; the content is
// built when the view first opens. `ToolWindowArea` moves it into the host of its place while it is open, else into
// its parking, and it tells the backend whether it can be seen (`toolWindows.viewVisible`).
import QtQuick
import QtQuick.Controls
import QtQuick.Window
import Ohcm
import Ohcm.Controls

Rectangle {
    id: view
    required property Item area
    required property string key
    required property var row
    readonly property string name: key
    // whether the user can see it: in a host, in a window that isn't minimized
    readonly property bool seen: visible && Window.window !== null && Window.visibility !== Window.Minimized
                                 && Window.visibility !== Window.Hidden
    // the size it asks for: its header and what its content asks for (for a compact view)
    readonly property int wantedHeight: header.height + Math.ceil(content.item ? content.item.implicitHeight : 0)
    readonly property int wantedWidth: Math.ceil(content.item ? content.item.implicitWidth : 0)

    objectName: "toolView_" + name
    anchors.fill: parent
    color: Theme.colors.surface
    Component.onCompleted: area.registerView(name, view)
    onSeenChanged: area.tools.setVisible(name, seen)

    ToolWindowHeader {
        id: header
        area: view.area
        name: view.name
        row: view.row
        width: parent.width
    }
    Item {
        id: body
        anchors { top: header.bottom; left: parent.left; right: parent.right; bottom: parent.bottom }
    }
    KeptLoader {
        id: content
        objectName: "toolContent_" + view.name
        parent: body
        area: body
        lazy: true
        shown: view.row.open
        source: view.row.source
        properties: ({app: view.area.app})
        // until the part provides its own, then the source takes its place
        sourceComponent: placeholder
    }

    // what shows until the part of the view provides its own (Phase 2 of the move to Qt Quick)
    Component {
        id: placeholder
        Item {
            objectName: "toolPlaceholder_" + view.name
            implicitHeight: Theme.controlHeight * 3
            Column {
                x: Math.round((parent.width - width) / 2)
                y: Math.round((parent.height - height) / 2)
                width: Math.ceil(caption.implicitWidth)
                spacing: Theme.space.xs
                Icon {
                    x: Math.round((parent.width - width) / 2)
                    name: view.row.icon
                    size: Theme.iconSize.xlarge
                    color: Theme.colors.text_muted
                }
                Label {
                    id: caption
                    width: parent.width
                    height: Math.ceil(implicitHeight)
                    horizontalAlignment: Text.AlignHCenter
                    text: view.row.title + " comes here"
                    color: Theme.colors.text_muted
                }
            }
        }
    }
}

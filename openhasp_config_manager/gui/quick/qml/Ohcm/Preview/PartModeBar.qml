// One line above the preview of a part tab (the widget window's `PartModeBar`): the part, a list to switch to another
// instance, what is worth knowing about it (an info icon), "Show the page" (the page around the instance, dimmed) and
// "Done" (closes the tab). In a narrow view the buttons show only their icons.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Rectangle {
    id: bar
    required property QtObject editor
    required property QtObject preview
    readonly property var part: editor.partBar
    readonly property bool compact: width < Theme.size.menuTextWidth * 2

    objectName: "partModeBar"
    implicitHeight: row.implicitHeight + 2 * Theme.space.xs
    color: Theme.colors.accent_tint
    Behavior on color { ColorFade {} }

    RowLayout {
        id: row
        anchors.fill: parent
        anchors.leftMargin: Theme.space.s
        anchors.rightMargin: Theme.space.s
        spacing: Theme.space.s

        Icon {
            name: "puzzle-edit-outline"
            size: Theme.iconSize.large
        }
        Label {
            id: title
            objectName: "partModeBar_title"
            // shrinks (elided) before anything else, as the widget window's bar
            Layout.fillWidth: true
            Layout.minimumWidth: Theme.space.l
            Layout.maximumWidth: Math.ceil(implicitWidth)
            text: bar.part.path.split("/").pop()
            elide: Text.ElideRight
            HoverHandler { id: titleHover }
            ToolTip.visible: titleHover.hovered
            ToolTip.text: "Editing the part " + bar.part.path
                + (bar.part.alone ? ", on its own"
                   : bar.part.current >= 0 ? ", instance at " + bar.part.instances[bar.part.current] : "")
        }
        ComboBox {
            id: instances
            objectName: "partModeBar_instances"
            visible: bar.preview.partInstances.length > 1
            Layout.fillWidth: true
            Layout.minimumWidth: Theme.size.buttonMinimum
            Layout.maximumWidth: Theme.size.menuTextWidth
            model: bar.preview.partInstances
            textRole: "short"
            currentIndex: bar.part.current
            onActivated: index => bar.editor.chooseInstance(index)
            ToolTip.visible: hovered
            ToolTip.text: "The instance of the part that is shown and edited: every other instance follows it"
                + (currentIndex >= 0 && currentIndex < bar.part.instances.length ? "\n" + bar.part.instances[currentIndex] : "")
        }
        Item {
            visible: !instances.visible
            Layout.fillWidth: true
        }
        IconButton {
            objectName: "partModeBar_info"
            visible: bar.part.hint !== ""
            iconName: "information-outline"
            tip: bar.part.hint
            focusPolicy: Qt.TabFocus
        }
        Button {
            objectName: "partModeBar_showPage"
            // only the icon in a narrow view: as wide as high
            Layout.preferredWidth: bar.compact ? implicitHeight : -1
            horizontalPadding: bar.compact ? Theme.space.xs : Theme.space.m
            text: bar.compact ? "" : "Show the page"
            icon.source: "image://icon/eye-outline"
            checkable: true
            checked: bar.part.showPage
            onClicked: bar.editor.setShowPage(checked)
            ToolTip.visible: hovered
            ToolTip.text: "Show the page around the instance, dimmed. Off: only the objects of the instance, zoomed to fit them"
        }
        Button {
            objectName: "partModeBar_done"
            // only the icon in a narrow view: as wide as high
            Layout.preferredWidth: bar.compact ? implicitHeight : -1
            horizontalPadding: bar.compact ? Theme.space.xs : Theme.space.m
            text: bar.compact ? "" : "Done"
            icon.source: "image://icon/check"
            onClicked: bar.editor.partDone()
            ToolTip.visible: hovered
            ToolTip.text: bar.part.alone
                ? "Close the tab of the part. Asks to save the part first if it has changes"
                : "Close the tab of the part. The changes of the part stay in the draft until you save"
        }
    }
}

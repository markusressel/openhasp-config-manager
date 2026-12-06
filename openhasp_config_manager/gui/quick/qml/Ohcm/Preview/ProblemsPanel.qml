// What is wrong with the objects of the page (the widget window's `ProblemsPanel`): a floating header with the counts;
// a click opens the list above it, over the plate, so the header stays small. A click on a problem selects its object.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

FloatingBar {
    id: panel
    required property QtObject preview
    readonly property bool error: preview.problemsSummary.severity === "error"

    objectName: "problemsPanel"

    ToolButton {
        id: header
        objectName: "problemsHeader"
        text: panel.preview.problemsSummary.text
        icon.source: "image://icon/" + (panel.error ? "alert-circle" : "alert")
        icon.color: panel.error ? Theme.colors.error : Theme.colors.warning
        display: AbstractButton.TextBesideIcon
        focusPolicy: Qt.TabFocus
        ToolTip.visible: hovered
        ToolTip.text: list.visible ? "Hide the list" : "Show what is wrong with the objects on this page"
        onClicked: list.toggle()

        Popover {
            id: list
            objectName: "problemsList"
            anchor: header
            title: "Problems on this page"
            preferredWidth: Theme.size.menuTextWidth + Theme.space.xl

            ListView {
                objectName: "problemsRows"
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(contentHeight, Theme.size.actionMenuHeight / 2)
                clip: true
                model: panel.preview.problems
                delegate: ItemDelegate {
                    id: rowItem
                    required property string key
                    required property var row
                    width: ListView.view.width
                    objectName: "problem_" + key
                    text: row.message
                    icon.source: "image://icon/" + (row.severity === "error" ? "alert-circle" : "alert")
                    icon.color: row.severity === "error" ? Theme.colors.error : Theme.colors.warning
                    onClicked: panel.preview.selectProblem(key)
                }
            }
        }
    }
}

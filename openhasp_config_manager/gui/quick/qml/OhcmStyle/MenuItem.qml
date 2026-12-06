// An entry of a menu: its icon, its text and its shortcut; `description` puts a line under it that says what it does.
import QtQuick
import QtQuick.Controls.impl
import QtQuick.Templates as T
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

T.MenuItem {
    id: control
    property string description: ""
    property string shortcutText: action && action.shortcut ? String(action.shortcut) : ""

    implicitWidth: Math.ceil(Math.max(implicitBackgroundWidth + leftInset + rightInset,
                                      implicitContentWidth + leftPadding + rightPadding))
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset,
                             implicitContentHeight + topPadding + bottomPadding,
                             implicitIndicatorHeight + topPadding + bottomPadding)
    padding: Theme.space.xs
    horizontalPadding: Theme.space.s
    spacing: Theme.space.s
    icon.width: Theme.iconSize.large
    icon.height: Theme.iconSize.large
    hoverEnabled: true

    contentItem: RowLayout {
        spacing: control.spacing
        Item {
            implicitWidth: Theme.iconSize.large
            implicitHeight: Theme.iconSize.large
            // a checkable item shows a check; another one shows the icon its action brings (`icon.source`)
            ColorImage {
                anchors.fill: parent
                visible: control.checkable ? control.checked : control.icon.source.toString() !== ""
                source: control.checkable ? "image://icon/check" : control.icon.source
                sourceSize: Qt.size(Theme.iconSize.large, Theme.iconSize.large)
                color: control.enabled ? Theme.colors.text : Theme.colors.text_muted
            }
        }
        TitleDetail {
            Layout.fillWidth: true
            title: control.text
            font: control.font
            titleColor: control.enabled ? Theme.colors.text : Theme.colors.text_muted
            detail: control.description
            rich: false
            detailWidth: Theme.size.menuTextWidth
        }
        Text {
            visible: control.shortcutText !== ""
            text: control.shortcutText
            font: control.font
            color: Theme.colors.text_muted
            Layout.leftMargin: Theme.space.l
        }
        Icon {
            visible: control.subMenu !== null
            name: "chevron-right"
            color: Theme.colors.text_muted
        }
    }

    // a menu highlights the entry under the mouse itself, so there is no `hovered` here
    background: SurfaceFill {
        implicitWidth: Theme.size.menuWidth
        implicitHeight: Theme.controlHeight
        radius: Theme.radius.small
        down: control.down
        selected: control.highlighted
    }
}

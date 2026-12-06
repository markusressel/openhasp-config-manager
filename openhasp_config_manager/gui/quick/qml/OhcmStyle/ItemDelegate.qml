// A row of a list: tinted under the mouse, in the accent tint while it is the one picked.
import QtQuick
import QtQuick.Controls.impl
import QtQuick.Templates as T
import Ohcm
import Ohcm.Controls

T.ItemDelegate {
    id: control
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

    contentItem: IconLabel {
        spacing: control.spacing
        mirrored: control.mirrored
        display: control.display
        alignment: control.display === IconLabel.IconOnly || control.display === IconLabel.TextUnderIcon ? Qt.AlignCenter : Qt.AlignLeft
        icon: control.icon
        text: control.text
        font: control.font
        color: control.enabled ? Theme.colors.text : Theme.colors.text_muted
        defaultIconColor: control.enabled ? Theme.colors.text : Theme.colors.text_muted
    }

    background: SurfaceFill {
        implicitWidth: Theme.size.itemWidth
        implicitHeight: Theme.controlHeight - 2 * Theme.space.xxs
        radius: Theme.radius.small
        down: control.down
        selected: control.highlighted
        hovered: control.hovered
    }
}

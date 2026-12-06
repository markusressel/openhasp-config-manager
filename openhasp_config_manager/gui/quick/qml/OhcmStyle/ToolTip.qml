// A tooltip: inside the window, on a raised card, after a short rest of the mouse; it fades in.
import QtQuick
import QtQuick.Templates as T
import Ohcm
import Ohcm.Controls

T.ToolTip {
    id: control
    popupType: T.Popup.Item
    // on whole pixels: a tooltip at half a pixel draws its edges and text blurred
    x: parent ? Math.round((parent.width - implicitWidth) / 2) : 0
    y: parent ? Math.round(parent.height) + Theme.space.xs : 0
    // a long text wraps at the widest a tooltip gets
    implicitWidth: Math.ceil(Math.min(Theme.size.tooltipWidth,
                                      Math.max(implicitBackgroundWidth + leftInset + rightInset,
                                               implicitContentWidth + leftPadding + rightPadding)))
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset,
                             implicitContentHeight + topPadding + bottomPadding)
    margins: Theme.space.s
    padding: Theme.space.s
    delay: Theme.tipDelay
    // as small as the help under an option
    font.pointSize: Theme.fontSize.caption
    closePolicy: T.Popup.CloseOnEscape | T.Popup.CloseOnPressOutsideParent | T.Popup.CloseOnReleaseOutsideParent

    enter: FadeInTransition {}
    exit: FadeOutTransition {}

    contentItem: Text {
        // `code` in a monospace font, and its line breaks
        text: Theme.tip(control.text)
        font: control.font
        wrapMode: Text.Wrap
        textFormat: Text.RichText
        color: Theme.colors.text
        linkColor: Theme.colors.accent
    }

    background: PopupBackground {
        radius: Theme.radius.medium
    }
}

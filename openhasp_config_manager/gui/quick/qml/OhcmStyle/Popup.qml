// A popup inside the window (never a window of its own: it would grab the keyboard and the mouse): a raised card
// that fades and grows in.
import QtQuick
import QtQuick.Templates as T
import Ohcm
import Ohcm.Controls

T.Popup {
    id: control
    popupType: T.Popup.Item
    implicitWidth: Math.ceil(Math.max(implicitBackgroundWidth + leftInset + rightInset,
                                      contentWidth + leftPadding + rightPadding))
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset,
                             contentHeight + topPadding + bottomPadding)
    padding: Theme.space.m

    enter: PopupEnter {}
    exit: FadeOutTransition {}

    background: PopupBackground {}

    T.Overlay.modal: PopupScrim {}
    T.Overlay.modeless: Item {}
}

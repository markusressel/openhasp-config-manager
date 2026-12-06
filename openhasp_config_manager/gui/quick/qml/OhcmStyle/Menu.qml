// A menu inside the window (never a popup window), fading and growing in from where it opens.
import QtQuick
import QtQuick.Controls.impl
import QtQuick.Templates as T
import QtQuick.Window
import Ohcm
import Ohcm.Controls

T.Menu {
    id: control
    popupType: T.Popup.Item

    implicitWidth: Math.ceil(Math.max(implicitBackgroundWidth + leftInset + rightInset,
                                      contentWidth + leftPadding + rightPadding))
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset,
                             contentHeight + topPadding + bottomPadding)
    margins: 0
    padding: Theme.space.xs
    overlap: 1  // a submenu shares its edge line with the menu it opens from
    transformOrigin: Item.TopLeft

    delegate: MenuItem { }

    enter: PopupEnter {}
    exit: FadeOutTransition {}

    contentItem: ListView {
        implicitHeight: contentHeight
        // as wide as the widest entry: the pattern of Qt's own Basic style (a list view has no width of its content)
        implicitWidth: {
            let widest = 0
            for (let i = 0; i < count; ++i) {
                const item = itemAtIndex(i)
                if (item) widest = Math.max(widest, item.implicitWidth)
            }
            return widest
        }
        model: control.contentModel
        // a menu that fits doesn't scroll; one without a window yet has no height to compare with
        interactive: Window.window ? contentHeight + control.topPadding + control.bottomPadding > control.height : false
        clip: true
        currentIndex: control.currentIndex
        ScrollIndicator.vertical: ScrollIndicator {}
    }

    background: PopupBackground {
        implicitWidth: Theme.size.menuWidth
    }

    T.Overlay.modal: PopupScrim {}
    T.Overlay.modeless: Item {}
}

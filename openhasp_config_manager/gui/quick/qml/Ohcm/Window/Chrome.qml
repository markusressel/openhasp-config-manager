// The ground of the bars around the center (menu bar, rails): the chrome color, and a hairline at the `edge` where it
// meets the content: `top`, `bottom`, `left`, `right`, or "" for none. From xtouch-daemon.
import QtQuick
import Ohcm
import Ohcm.Controls

Rectangle {
    id: chrome
    property string edge: ""

    color: Theme.colors.chrome
    Behavior on color { ColorFade {} }

    Divider {
        visible: chrome.edge !== ""
        vertical: chrome.edge === "left" || chrome.edge === "right"
        anchors.top: chrome.edge === "top" ? chrome.top : undefined
        anchors.bottom: chrome.edge === "bottom" ? chrome.bottom : undefined
        anchors.left: chrome.edge === "left" ? chrome.left : undefined
        anchors.right: chrome.edge === "right" ? chrome.right : undefined
    }
}

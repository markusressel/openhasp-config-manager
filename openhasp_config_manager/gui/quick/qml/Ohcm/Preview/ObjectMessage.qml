// A message next to an object of the plate (`view.message`, e.g. why it can't be moved): below the object, or above it
// where there is no room below, inside the view. It goes with the next click or after a while (the backend says when).
import QtQuick
import QtQuick.Controls
import Ohcm
import Ohcm.Controls

Rectangle {
    id: bubble
    required property var message
    // the area it stays inside (the preview)
    required property Item area

    readonly property real below: message.bottom + Theme.space.xs
    objectName: "objectMessage"
    visible: opacity > 0
    opacity: message.shown ? 1 : 0
    Behavior on opacity { NumberFade {} }
    // never wider than the preview: it wraps instead
    width: Math.ceil(Math.min(text.implicitWidth + 2 * Theme.space.s, Theme.size.dialogWidth - Theme.space.xxl * 3,
                              area.width - 2 * Theme.space.xs))
    height: Math.ceil(text.implicitHeight + 2 * Theme.space.xs)
    x: Math.round(Math.max(Theme.space.xs, Math.min(message.x, area.width - width - Theme.space.xs)))
    y: Math.round(Math.max(Theme.space.xs,
                           below + height > area.height ? message.top - Theme.space.xs - height : below))
    radius: Theme.radius.medium
    color: Theme.colors.raised
    border.width: Theme.borderWidth
    border.color: Theme.colors.border

    Label {
        id: text
        objectName: "objectMessage_text"
        x: Theme.space.s
        y: Theme.space.xs
        width: bubble.width - 2 * Theme.space.s
        wrapMode: Text.Wrap
        text: bubble.message.text
    }
}

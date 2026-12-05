// A `Banner` that grows in and out of a column when `shown` changes, so what is under it moves along. Its child is
// the buttons of the banner (several go into a `Row`). `bannerName` is the `objectName` of the banner itself (the one tests find).
import QtQuick
import Ohcm

Reveal {
    id: reveal
    property string tone: "neutral"
    property string text: ""
    property string bannerName: ""
    default property Component actions

    content: Banner {
        objectName: reveal.bannerName
        width: parent.width
        tone: reveal.tone
        text: reveal.text
        Loader { sourceComponent: reveal.actions }
    }
}

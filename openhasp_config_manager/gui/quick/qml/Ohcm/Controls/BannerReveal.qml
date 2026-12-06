// A `Banner` that grows in and out of a column when `shown` changes, so what is under it moves along. Its child is
// the buttons of the banner (several go into a `Row`). `bannerName` is the `objectName` of the banner itself (the one tests find).
// The room around the banner (`margins`, `bottomMargin`) is part of what grows and shrinks: margins of a layout around
// it would come and go at once while the banner animates.
import QtQuick
import Ohcm

Reveal {
    id: reveal
    property string tone: "neutral"
    property string text: ""
    property string bannerName: ""
    property int margins: 0
    property int bottomMargin: margins
    default property Component actions

    content: Item {
        width: parent.width
        height: banner.height + reveal.margins + reveal.bottomMargin
        Banner {
            id: banner
            objectName: reveal.bannerName
            x: reveal.margins
            y: reveal.margins
            width: parent.width - 2 * reveal.margins
            tone: reveal.tone
            text: reveal.text
            Loader { sourceComponent: reveal.actions }
        }
    }
}

// Something that comes and goes in a column: it grows from no height to its own and fades in, or shrinks away and
// fades out, so what is under it moves along (the QML side of `reveal`). Its child goes into it as the content.
//
// The content is built the first time `shown` is true, and stays built after, so it can shrink and fade away. A row
// with many details builds only the ones that ever show. As the content is a `Component`, an `id` in it is not
// visible outside of it: what other parts need is a property of the content's own root, which `contentItem` gives.
// Names of the Loader hide the ids of the same name around the content: never call an `id` that the content uses
// `item`, `status`, `source`, `active` or `progress`.
import QtQuick
import Ohcm

Item {
    id: reveal
    property bool shown: true
    default property Component content
    // the root of the content, `null` until it is built
    readonly property Item contentItem: holder.item

    implicitHeight: shown && holder.item ? holder.item.height : 0
    height: implicitHeight
    visible: height > 0 || shown
    clip: true
    opacity: shown ? 1 : 0
    // a part that comes with a new page doesn't grow: `ResizeAnimation` takes no time while the page is built
    Behavior on implicitHeight { ResizeAnimation {} }
    Behavior on opacity { ResizeAnimation {} }

    Loader {
        id: holder
        width: reveal.width
        active: false
        sourceComponent: reveal.content
        // once it has shown, the content stays
        Binding on active { when: reveal.shown; value: true; restoreMode: Binding.RestoreNone }
    }
}

// A copy of a list or map that is replaced only when its content changes. A model that changes a row in place hands
// QML new objects with the same content each time, and a `Repeater` over them would make all its items anew (and
// lose their hover and animation); reading `value` instead keeps the same object while the content stays.
import QtQuick

QtObject {
    id: stable
    // what to copy, e.g. `row.chips` of a row of a model
    property var source
    // `source` as long as its content is the same as when `value` was set last
    property var value: []
    // the content of `value` as JSON, what a new `source` is compared with
    property string content: ""

    function update() {
        const text = JSON.stringify(source)
        if (text !== content) {
            content = text
            value = source
        }
    }

    onSourceChanged: update()
    Component.onCompleted: update()
}

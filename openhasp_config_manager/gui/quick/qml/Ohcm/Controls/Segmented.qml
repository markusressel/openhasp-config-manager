// A row of buttons of which one is checked, like the field of a choice: a `SegmentGroup` made from a list. `items` is
// `[{value, text, checked, visible, enabled, tip}]`: the one that is `checked` is on (none while another thing is
// picked elsewhere), one that is not `visible` grows away, one that is not `enabled` can't be pressed, `tip` is its
// tooltip. A click says `picked(value)`; the checked one follows `items`, so the page decides. The button of a value is
// named `<objectName>_<value>` (`segment_<value>` without an `objectName`). Without `takesFocus` the keyboard never
// reaches the buttons (a key typed elsewhere must not press one).
import QtQuick
import Ohcm

SegmentGroup {
    id: segmented
    property var items: []
    property bool takesFocus: true
    signal picked(string value)

    Repeater {
        model: segmented.items
        SegmentButton {
            required property var modelData
            objectName: (segmented.objectName !== "" ? segmented.objectName + "_" : "segment_") + modelData.value
            text: modelData.text
            checked: modelData.checked === true
            shown: modelData.visible !== false
            enabled: modelData.enabled !== false
            tip: modelData.tip ?? ""
            focusPolicy: segmented.takesFocus ? Qt.StrongFocus : Qt.NoFocus
            onClicked: segmented.picked(modelData.value)
        }
    }
}

// An icon of the icon set (`name`, e.g. `plus`: see `gui/quick/icons.py`) in `color`, `size` px square. It is
// hidden while there is no `name`. Where Qt wants an `icon.source` (in a button), use `"image://icon/" + name`.
import QtQuick
import QtQuick.Controls.impl
import Ohcm

ColorImage {
    id: icon
    property string name: ""
    property int size: Theme.iconSize.medium

    visible: name !== ""
    source: name !== "" ? "image://icon/" + name : ""
    sourceSize: Qt.size(size, size)
    width: size
    height: size
    color: Theme.colors.text
}

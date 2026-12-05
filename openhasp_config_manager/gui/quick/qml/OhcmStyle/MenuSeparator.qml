// The line between the entries of a menu.
import QtQuick
import QtQuick.Templates as T
import Ohcm
import Ohcm.Controls

T.MenuSeparator {
    implicitHeight: Theme.space.s + 1
    contentItem: Divider {}
    verticalPadding: Theme.space.xs
}

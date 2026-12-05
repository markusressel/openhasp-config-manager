// The heading of a section of a page: bold, in the section size.
import QtQuick
import QtQuick.Controls
import Ohcm

Label {
    font.pointSize: Theme.fontSize.section
    font.bold: true
    color: Theme.colors.text
    topPadding: Theme.space.s
}

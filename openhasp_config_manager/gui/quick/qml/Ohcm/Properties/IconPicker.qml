// The icons built into openHASP, to insert into a text (a popover at its button): a search field and the list of the
// icons whose name has what is typed. Up and Down move in the list, Enter or a click inserts the icon (`chosen` with the
// character openHASP writes for it), Esc closes it.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Popover {
    id: picker
    required property QtObject inspector
    property var icons: []
    signal chosen(string char)

    objectName: "iconPicker"
    title: "Insert icon"
    preferredWidth: Theme.size.dialogWidth - Theme.space.xl * 4

    function choose(index) {
        if (index < 0 || index >= icons.length) return
        const char = icons[index].char
        close()
        chosen(char)
    }

    onAboutToShow: {
        search.text = ""
        icons = inspector.icons("")
        list.currentIndex = 0
    }
    onOpened: search.forceActiveFocus()

    TextField {
        id: search
        objectName: "iconPicker_search"
        Layout.fillWidth: true
        placeholderText: "Search icons…"
        onTextEdited: {
            picker.icons = picker.inspector.icons(text)
            list.currentIndex = picker.icons.length > 0 ? 0 : -1
        }
        Keys.onDownPressed: list.currentIndex = Math.min(picker.icons.length - 1, list.currentIndex + 1)
        Keys.onUpPressed: list.currentIndex = Math.max(0, list.currentIndex - 1)
        Keys.onReturnPressed: picker.choose(list.currentIndex)
        Keys.onEnterPressed: picker.choose(list.currentIndex)
    }

    ListView {
        id: list
        objectName: "iconPicker_list"
        Layout.fillWidth: true
        Layout.preferredHeight: Theme.controlHeight * 8
        clip: true
        model: picker.icons
        highlightMoveDuration: 0
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { }
        onCurrentIndexChanged: positionViewAtIndex(currentIndex, ListView.Contain)
        delegate: ItemDelegate {
            required property var modelData
            required property int index
            objectName: "icon_" + modelData.name
            width: ListView.view.width
            focusPolicy: Qt.NoFocus
            highlighted: ListView.isCurrentItem
            text: modelData.name
            icon.source: "image://icon/" + modelData.name
            onClicked: picker.choose(index)
        }
        Label {
            anchors.centerIn: parent
            visible: picker.icons.length === 0
            text: "No icon has this name."
            color: Theme.colors.text_muted
        }
    }
}

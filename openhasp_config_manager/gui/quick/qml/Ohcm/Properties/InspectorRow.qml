// A row of the inspector (`inspector.rows`, see `_row` in properties/inspector.py): a group heading, a property, a
// read-only value of an included object, or a part of the `!include` (its title, a section `vars`/`for`, a value, a new
// name, an `!include` inside of the part). The kind of a row never changes (it is part of its key).
// Shift+F1 (What's This) in a row of a property shows the help card of its name, as the mouse on the name does. Not F1:
// that is the application's shortcut of the keys, which acts before a row sees the key.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Item {
    id: line
    required property string key
    required property var row
    required property QtObject inspector
    property int labelWidth: Theme.controlHeight * 4
    property HelpPopup help: null

    objectName: "row_" + key.substring(key.indexOf("/") + 1)
    implicitHeight: loader.item ? loader.item.height : 0
    height: implicitHeight

    // the name the help card is about (a property or a value), null in rows without one
    property Item nameLabel: null
    function isHelpKey(event) {
        return event.key === Qt.Key_F1 && event.modifiers === Qt.ShiftModifier && line.help !== null && line.nameLabel !== null
    }
    Keys.onPressed: event => {
        if (line.isHelpKey(event))
            event.accepted = line.help.showByKey(line.nameLabel, line.row.name, line.Window.activeFocusItem)
    }

    Loader {
        id: loader
        width: line.width
        sourceComponent: {
            switch (line.row.kind) {
            case "group": return groupRow
            case "property": return propertyRow
            case "value": return valueRow
            case "instance": return instanceRow
            case "section": return sectionRow
            case "directive": return directiveRow
            case "add": return addRow
            case "nested": return nestedRow
            }
            return null
        }
    }

    // the name of a property (or a value), right-aligned, the hover help on it; muted while the file doesn't have it
    component NameLabel: Label {
        id: name
        property string helpKey: ""
        objectName: "name"
        width: line.labelWidth
        horizontalAlignment: Text.AlignRight
        elide: Text.ElideLeft
        color: line.row.muted ? Theme.colors.text_muted : Theme.colors.text
        text: line.row.title + ":"
        Component.onCompleted: if (helpKey !== "") line.nameLabel = name
        HoverHandler {
            id: hover
            enabled: name.helpKey !== "" && line.help !== null
            onHoveredChanged: line.help.hover(name, name.helpKey, hovered)
        }
    }

    // a line of what a field means (`= rendered`) or what is wrong with it
    component Note: Label {
        property bool problem: false
        visible: text !== ""
        width: parent ? parent.width : 0
        wrapMode: Text.Wrap
        font.pointSize: Theme.fontSize.caption
        color: problem ? Theme.colors.error : Theme.colors.text_muted
    }

    Component {
        id: groupRow
        Label {
            objectName: "group"
            topPadding: Theme.space.s
            text: line.row.title.toUpperCase()
            font.pointSize: Theme.fontSize.caption
            font.bold: true
            font.letterSpacing: 1
            color: Theme.colors.text_muted
        }
    }

    Component {
        id: propertyRow
        Item {
            implicitHeight: Math.max(fieldColumn.implicitHeight, Theme.controlHeight)
            IconButton {
                id: reset
                objectName: "reset"
                width: Theme.size.stepWidth
                height: width
                y: Math.round((Theme.controlHeight - height) / 2)
                iconName: "undo"
                tip: line.row.resetTip
                // the room stays, so the names line up
                opacity: line.row.changed ? 1 : 0
                enabled: line.row.changed
                Behavior on opacity { NumberFade {} }
                onClicked: line.inspector.reset(line.row.name)
            }
            NameLabel {
                x: reset.width
                width: line.labelWidth - reset.width
                height: Theme.controlHeight
                verticalAlignment: Text.AlignVCenter
                helpKey: line.row.name
            }
            Column {
                id: fieldColumn
                x: line.labelWidth + Theme.space.s
                width: line.width - x - toggle.width - Theme.space.xxs
                spacing: Theme.space.xxs
                PropertyField {
                    width: parent.width
                    rowKey: line.key
                    row: line.row
                    inspector: line.inspector
                }
                Note { text: line.row.valueHint }
                Note { text: line.row.error; problem: true; objectName: "error" }
            }
            IconButton {
                id: toggle
                objectName: "template"
                x: line.width - width
                iconName: "code-braces"
                checkable: true
                checked: line.row.templateMode
                enabled: line.row.canTemplate
                tip: "Use a template (Jinja, with the variables of a deployment) instead of a value"
                onToggled: line.inspector.setTemplateMode(line.row.name, checked)
            }
        }
    }

    Component {
        id: valueRow
        RowLayout {
            spacing: Theme.space.s
            NameLabel {
                Layout.preferredWidth: line.labelWidth
                Layout.alignment: Qt.AlignTop
                helpKey: line.row.name
            }
            TextEdit {
                objectName: "value"
                Layout.fillWidth: true
                readOnly: true
                selectByMouse: true
                wrapMode: Text.Wrap
                color: Theme.colors.text
                selectionColor: Theme.colors.accent
                selectedTextColor: Theme.colors.on_accent
                font.pointSize: Theme.fontSize.body
                text: line.row.text
                HoverTip { text: line.row.tip }
            }
        }
    }

    Component {
        id: instanceRow
        Column {
            spacing: Theme.space.xs
            Label {
                topPadding: Theme.space.s
                text: line.row.title.toUpperCase()
                font.pointSize: Theme.fontSize.caption
                font.bold: true
                font.letterSpacing: 1
                color: Theme.colors.text_muted
            }
            RowLayout {
                width: parent.width
                spacing: Theme.space.xs
                Label {
                    objectName: "instance_title"
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: Theme.colors.text_muted
                    text: line.row.text
                }
                Chip {
                    objectName: "instance_badge"
                    Layout.alignment: Qt.AlignTop
                    visible: line.row.badge !== ""
                    text: line.row.badge
                    hue: Theme.colors.warning
                    HoverTip { text: line.row.badgeTip }
                }
            }
            Note { text: line.row.valueHint }
        }
    }

    Component {
        id: sectionRow
        Column {
            spacing: Theme.space.xxs
            Label {
                topPadding: Theme.space.xs
                text: line.row.title
                font.bold: true
            }
            Note { text: line.row.text }
            Note { text: line.row.error; problem: true; objectName: line.row.section + "_error" }
        }
    }

    Component {
        id: directiveRow
        Item {
            implicitHeight: Math.max(directiveColumn.implicitHeight, Theme.controlHeight)
            IconButton {
                id: removeName
                objectName: "remove " + line.row.section + "." + line.row.name
                width: Theme.size.stepWidth
                height: width
                y: Math.round((Theme.controlHeight - height) / 2)
                iconName: "close"
                tip: "Remove " + line.row.name + " from " + line.row.section
                onClicked: line.inspector.removeDirective(line.row.section, line.row.name)
            }
            NameLabel {
                x: removeName.width
                width: line.labelWidth - removeName.width
                height: Theme.controlHeight
                verticalAlignment: Text.AlignVCenter
            }
            Column {
                id: directiveColumn
                x: line.labelWidth + Theme.space.s
                width: line.width - x - directiveToggle.width - Theme.space.xxs
                spacing: Theme.space.xxs
                TemplateField {
                    objectName: line.row.section + "." + line.row.name
                    width: parent.width
                    rowKey: line.key
                    row: line.row
                    inspector: line.inspector
                    section: line.row.section
                    suggesting: line.row.templateMode
                    onEdited: (text, cursor) => line.inspector.setDirective(line.row.section, line.row.name, text, cursor)
                    onReverted: line.inspector.revertDirective(line.row.section, line.row.name)
                }
                Note { text: line.row.valueHint; objectName: "instance_value" }
                Note { text: line.row.error; problem: true; objectName: "error" }
            }
            IconButton {
                id: directiveToggle
                objectName: "template"
                x: line.width - width
                iconName: "code-braces"
                checkable: true
                checked: line.row.templateMode
                tip: "Use a template (Jinja, with the variables of the file of the !include) instead of a value"
                onToggled: line.inspector.setDirectiveTemplateMode(line.row.section, line.row.name, checked)
            }
        }
    }

    Component {
        id: addRow
        RowLayout {
            id: adding
            spacing: Theme.space.xs
            function apply() {
                if (line.inspector.addDirective(line.row.section, newName.text, newValue.text)) {
                    newName.text = ""
                    newValue.text = ""
                }
            }
            TextField {
                id: newName
                objectName: line.row.section + " new name"
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                placeholderText: "name"
                ToolTip.visible: hovered
                ToolTip.text: line.row.title
                Keys.onReturnPressed: adding.apply()
                Keys.onEnterPressed: adding.apply()
            }
            TextField {
                id: newValue
                objectName: line.row.section + " new value"
                Layout.fillWidth: true
                Layout.preferredWidth: 2
                placeholderText: line.row.placeholder
                ToolTip.visible: hovered
                ToolTip.text: line.row.tip
                Keys.onReturnPressed: adding.apply()
                Keys.onEnterPressed: adding.apply()
            }
            IconButton {
                objectName: "add " + line.row.section
                iconName: "plus"
                tip: "Add the name to " + line.row.section
                onClicked: adding.apply()
            }
        }
    }

    Component {
        id: nestedRow
        Column {
            spacing: Theme.space.xs
            Note { text: line.row.text }
            Button {
                objectName: "nested_open"
                text: "Go to the !include"
                icon.source: "image://icon/file-code-outline"
                ToolTip.visible: hovered
                ToolTip.text: "It is written in a part: change it there"
                onClicked: line.inspector.open(line.row.path, line.row.line)
            }
        }
    }
}

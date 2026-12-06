// The explanation of a property, value, placeholder or command and, above it, the problems of what it is about: the
// card of the hover and of the completion list in the code editor, and of a name in the properties. `help` is
// complete (`shown`, `name`, `kind`, `summary` with `code`, `details` of `{label, text}`, `url`), `issues` are
// `{severity, text}`. `interactive` adds the link to the docs; `selectable` lets the mouse select its text (a card the
// mouse can enter).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm

Card {
    id: card
    property var help: ({shown: false, name: "", kind: "", summary: "", details: [], url: ""})
    property var issues: []
    property bool interactive: true
    property bool selectable: true
    property string monoFamily: Theme.codeFont

    width: Theme.size.menuTextWidth + 2 * padding
    spacing: Theme.space.s

    // a text of the card: rich text (`code`, links) that the mouse can select while the card is `selectable`
    component CardText: TextEdit {
        readOnly: true
        selectByMouse: card.selectable
        activeFocusOnPress: false
        textFormat: TextEdit.RichText
        wrapMode: TextEdit.Wrap
        color: Theme.colors.text
        font.pointSize: Theme.fontSize.body
        selectionColor: Theme.colors.accent
        selectedTextColor: Theme.colors.on_accent
    }

    Repeater {
        model: card.issues
        RowLayout {
            required property var modelData
            width: parent.width
            spacing: Theme.space.s
            Dot {
                Layout.alignment: Qt.AlignTop
                Layout.topMargin: Theme.space.xs
                size: Theme.dot.small
                hue: modelData.severity === "error" ? Theme.colors.error
                    : modelData.severity === "warning" ? Theme.colors.warning : Theme.colors.text_muted
            }
            CardText {
                objectName: "helpIssue"
                Layout.fillWidth: true
                text: Theme.tip(modelData.text)
            }
        }
    }
    RowLayout {
        visible: card.help.shown && card.help.name !== ""
        width: parent.width
        spacing: Theme.space.s
        CardText {
            objectName: "helpName"
            Layout.fillWidth: true
            textFormat: TextEdit.PlainText
            wrapMode: TextEdit.NoWrap
            text: card.help.name
            font.family: card.monoFamily
            font.bold: true
            color: Theme.colors.accent
        }
        Chip {
            visible: card.help.kind !== ""
            text: card.help.kind
            hue: Theme.colors.tone_neutral
        }
    }
    CardText {
        objectName: "helpSummary"
        visible: card.help.shown && card.help.summary !== ""
        width: parent.width
        text: Theme.tip(card.help.summary)
    }
    Repeater {
        model: card.help.shown ? card.help.details : []
        RowLayout {
            required property var modelData
            width: parent.width
            spacing: Theme.space.s
            Label {
                Layout.alignment: Qt.AlignTop
                text: modelData.label
                color: Theme.colors.text_muted
            }
            CardText {
                Layout.fillWidth: true
                text: Theme.tip(modelData.text)
            }
        }
    }
    Divider {
        visible: card.interactive && card.help.shown && card.help.url !== ""
        width: parent.width
    }
    Label {
        objectName: "helpLink"
        visible: card.interactive && card.help.shown && card.help.url !== ""
        text: Theme.rich('<a href="' + card.help.url + '">View in the openHASP docs</a>')
        textFormat: Text.RichText
        font.pointSize: Theme.fontSize.caption
        onLinkActivated: link => Qt.openUrlExternally(link)
        HoverHandler { cursorShape: Qt.PointingHandCursor }
    }
}

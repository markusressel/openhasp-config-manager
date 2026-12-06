// The explanation of a property, value, placeholder or command (`help` of the backend: `name`, `kind`, `summary` with
// `code`, `details`, `url`) and, above it, the problems of a line (`issues`). A card of the hover and the one next to the
// completion list; `interactive` adds the link to the docs.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Ohcm
import Ohcm.Controls

Card {
    id: card
    property var help: ({shown: false, name: "", kind: "", summary: "", details: [], url: ""})
    property var issues: []
    property bool interactive: true
    property string monoFamily: Theme.codeFont
    readonly property int bodyWidth: Theme.size.menuTextWidth

    width: bodyWidth + 2 * padding
    spacing: Theme.space.s

    Repeater {
        model: card.issues
        RowLayout {
            required property var modelData
            width: card.bodyWidth
            spacing: Theme.space.s
            Dot {
                Layout.alignment: Qt.AlignTop
                Layout.topMargin: Theme.space.xs
                size: Theme.dot.small
                hue: modelData.severity === "error" ? Theme.colors.error : Theme.colors.warning
            }
            Label {
                objectName: "cardIssue"
                Layout.fillWidth: true
                text: Theme.tip(modelData.text)
                textFormat: Text.RichText
                wrapMode: Text.Wrap
            }
        }
    }
    RowLayout {
        visible: card.help.shown
        width: card.bodyWidth
        spacing: Theme.space.s
        Label {
            objectName: "cardName"
            Layout.fillWidth: true
            text: card.help.name
            font.family: card.monoFamily
            font.bold: true
            color: Theme.colors.accent
            elide: Text.ElideRight
        }
        Pill {
            visible: card.help.kind !== ""
            text: card.help.kind
        }
    }
    Label {
        objectName: "cardSummary"
        visible: card.help.shown
        width: card.bodyWidth
        text: Theme.tip(card.help.summary)
        textFormat: Text.RichText
        wrapMode: Text.Wrap
    }
    Repeater {
        model: card.help.shown ? card.help.details : []
        RowLayout {
            required property var modelData
            width: card.bodyWidth
            spacing: Theme.space.s
            Label {
                Layout.alignment: Qt.AlignTop
                text: modelData.label
                color: Theme.colors.text_muted
            }
            Label {
                Layout.fillWidth: true
                text: Theme.tip(modelData.text)
                textFormat: Text.RichText
                wrapMode: Text.Wrap
            }
        }
    }
    Divider {
        visible: card.interactive && card.help.shown && card.help.url !== ""
        width: card.bodyWidth
    }
    Label {
        objectName: "cardLink"
        visible: card.interactive && card.help.shown && card.help.url !== ""
        text: Theme.rich('<a href="' + card.help.url + '">View in the openHASP docs</a>')
        textFormat: Text.RichText
        font.pointSize: Theme.fontSize.caption
        onLinkActivated: link => Qt.openUrlExternally(link)
        HoverHandler { cursorShape: Qt.PointingHandCursor }
    }
}

// A text to read that the mouse can select and Ctrl+C copies (a message, a hint, a help text): looks like a `Label`,
// wraps, plain text unless `textFormat` says otherwise.
import QtQuick
import Ohcm

TextEdit {
    readOnly: true
    selectByMouse: true
    wrapMode: TextEdit.Wrap
    textFormat: TextEdit.PlainText
    color: Theme.colors.text
    font.pointSize: Theme.fontSize.body
    selectionColor: Theme.colors.accent
    selectedTextColor: Theme.colors.on_accent
    // Tab skips it; a click gives it the focus, so Ctrl+C copies what the mouse selected
    activeFocusOnTab: false
}

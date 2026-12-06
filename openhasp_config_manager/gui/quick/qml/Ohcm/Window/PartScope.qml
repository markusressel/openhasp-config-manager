// The root of the view of a part (the preview, the properties, the code editor, ...): when the focus comes into it, the
// Edit menu goes to its backend (`app.shell.setFocusPart`, see window/shell.py). A press inside gives it the focus,
// unless something in it takes it itself.
import QtQuick

FocusScope {
    id: scope
    required property QtObject app
    // the name of the part, as its backend says it (`PartBackend.name`)
    required property string part

    objectName: "partScope_" + part
    onActiveFocusChanged: if (activeFocus) app.shell.setFocusPart(part)

    TapHandler {
        // passive: what is under the press still gets it
        grabPermissions: PointerHandler.TakeOverForbidden
        gesturePolicy: TapHandler.DragThreshold
        onPressedChanged: if (pressed && !scope.activeFocus) scope.forceActiveFocus(Qt.MouseFocusReason)
    }
}

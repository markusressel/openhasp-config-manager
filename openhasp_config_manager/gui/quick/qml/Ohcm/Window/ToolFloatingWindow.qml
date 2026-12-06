// The window of a floating view (`toolWindows.setFloating`): a window of its own over the main window (`main`, its
// transient parent), with the theme's colors and font (our `ApplicationWindow`). `ToolWindowArea.arrange` moves the view
// (`ToolView`, with what it built) into it while the view floats and is open, and out again before it hides, so the
// view is never destroyed with it. Made when the view first floats, kept after.
//
// It shows where it was last (`toolWindows.windowGeometry`) and tells the backend when it moves or changes its size.
// Closing it closes the view, as the floating docks of the widget window do; it hides without closing the view while
// the main window hides (the app ends), so the view floats again at the next start.
import QtQuick
import QtQuick.Controls
import Ohcm

ApplicationWindow {
    id: floating
    required property Item area
    required property string name
    required property var row
    required property Window main
    // it shows while its view floats and is open, and the main window shows
    readonly property bool wanted: main.visible && row.floating && row.open
    // the geometry it was given is being applied: not the user's
    property bool placing: false

    objectName: "toolWindow_" + name
    title: row.title + " – " + main.title
    transientParent: main
    minimumWidth: area.tools.windowMinimumWidth
    minimumHeight: area.tools.windowMinimumHeight
    visible: false

    function place() {
        const at = area.tools.windowGeometry(name)
        placing = true
        x = at.x
        y = at.y
        width = at.width
        height = at.height
        placing = false
    }

    // Shows or hides it as its view wants. The view moves in before the window shows and out before it hides
    // (`arrange` reads `wanted`), so it isn't drawn in a window that is going.
    function follow() {
        if (wanted && !visible) {
            place()
            area.arrange()
            visible = true
            requestActivate()
        } else if (!wanted && visible) {
            area.arrange()
            visible = false
        } else {
            area.arrange()
        }
    }

    onWantedChanged: follow()
    Component.onCompleted: {
        area.registerWindow(name, floating)
        follow()
    }
    // closed by the user (its close button, the window manager): the view closes
    onClosing: if (wanted) area.tools.close(name)

    function keep() {
        if (visible && !placing)
            area.tools.setWindowGeometry(name, x, y, width, height)
    }
    onXChanged: keep()
    onYChanged: keep()
    onWidthChanged: keep()
    onHeightChanged: keep()
}

// The design tokens (see gui/quick/theme.py): the colors of the theme shown, the spacing scale, the radii, the sizes
// (controls, their parts, icons, dots), the alphas of hover and press, the tooltip delays, and the durations of the motion (0 while it is off: in tests and screenshots).
pragma Singleton
import QtQuick

QtObject {
    readonly property QtObject backend: ohcmTheme

    readonly property string mode: backend.mode
    readonly property bool dark: backend.dark
    readonly property var colors: backend.colors
    readonly property var layer: backend.layer
    readonly property var wash: backend.wash
    readonly property var space: backend.space
    readonly property var radius: backend.radius
    readonly property int controlHeight: backend.controlHeight
    readonly property var size: backend.size
    // the size the window opens with: not scaled
    readonly property var windowSize: backend.windowSize
    readonly property var iconSize: backend.iconSize
    readonly property var dot: backend.dot
    readonly property int focusWidth: backend.focusWidth
    readonly property int borderWidth: backend.borderWidth
    // the family of the font of code, logs and keys
    readonly property string codeFont: backend.codeFont
    readonly property real disabledOpacity: backend.disabledOpacity
    readonly property int placeholderDelay: backend.placeholderDelay
    readonly property int tipDelay: backend.tipDelay
    readonly property int tipDelayLong: backend.tipDelayLong
    readonly property var fontSize: backend.fontSize
    // the scale of the window: a factor (1.0 at 100 %) and in percent; every size above is scaled already
    readonly property real scale: backend.scale
    readonly property int scalePercent: backend.scalePercent
    readonly property bool motion: backend.motion
    readonly property int fade: backend.fade
    readonly property int resize: backend.resize
    readonly property int pulse: backend.pulse

    // The color of a tone: `good`, `warn`, `bad`, `neutral` or `accent`; anything else is `neutral`
    function tone(name) {
        switch (name) {
        case "good": return colors.tone_good
        case "warn": return colors.tone_warn
        case "bad": return colors.tone_bad
        case "accent": return colors.accent
        default: return colors.tone_neutral
        }
    }

    // Rich text with `@error` (any name of `colors`) as the color and links in the accent
    function rich(markup) {
        return backend.resolveMarkup(markup)
    }

    // A tooltip as rich text: escaped, `code` in a monospace font, its line breaks kept
    function tip(text) {
        return backend.tipMarkup(text)
    }

    // `color` at `alpha` (0..1): the background a color tints
    function tint(color, alpha) {
        const c = Qt.color(color)
        return Qt.rgba(c.r, c.g, c.b, alpha)
    }
}

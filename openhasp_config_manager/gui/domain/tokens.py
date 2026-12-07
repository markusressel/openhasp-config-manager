"""
The design tokens of the GUI in Qt Quick (spacing, radii, type scale, motion) and the colors of both themes, without Qt.
`gui/quick/theme.py` hands them to QML as the singleton `Theme`.

The colors follow the palettes One Dark and GitHub light of qt_themes. Every text
color has a contrast of at least 4.5:1 (WCAG 2.2 AA) on the surfaces it is used on, and the outlines of controls at least
3:1; `TEXT_ON` and `OUTLINE_ON` name the pairs, and a test measures them (`tests/gui/quick/tokens_test.py`).
"""

from dataclasses import dataclass, fields
from enum import StrEnum


class ThemeMode(StrEnum):
    DARK = "dark"
    LIGHT = "light"


# -- spacing, sizes and type: the same in both themes -------------------------------------------------------------


class Space:
    """The spacing scale, on a 4 px grid: margins and gaps use these, so the window lines up."""

    XXS = 2
    """Half a step: the hairline gap between neighbors and the padding of the smallest controls."""
    XS = 4
    S = 8
    M = 12
    L = 16
    XL = 24
    XXL = 32


class Radius:
    SMALL = 4
    """Menu items, tool buttons, scroll bars."""
    MEDIUM = 6
    """Buttons and fields."""
    LARGE = 8
    """Cards."""
    PILL = 12
    """Chips: half their height, so they are round at the ends."""


class Motion:
    """How long things take to change: short enough not to wait for, long enough to follow."""

    RESIZE = 200
    """Something that grows, shrinks or moves (a card, a row that comes or goes, a side that opens), in ms."""
    FADE = 150
    """A change of the look that fades (a color, a text, a page), in ms."""
    PULSE = 1400
    """One wave of a placeholder while it waits (a row brightens and dims, the next a little later), in ms."""
    PLACEHOLDER_DELAY = 100
    """
    How long a part may take to build before a placeholder shows for it, in ms: a faster build shows the content
    directly. A display rule, not a wait for work: it applies with the motion off too.
    """
    enabled = True
    """False: every change happens at once (in tests and screenshots, see `gui/quick/theme.py`)."""


CONTROL_HEIGHT = 32
"""The height of buttons, fields and choices (incl. the border), so a row of them lines up."""

FOCUS_WIDTH = 2
"""The width of the outline of the control that has the keyboard focus, in px."""

BORDER_WIDTH = 1
"""The width of the outline of a control, a card or a bar without the focus, in px."""

DISABLED_OPACITY = 0.6
"""The opacity of the surface of a control that is switched off."""


class Size:
    """The sizes of the parts of controls, in px, that no other token covers: the style and the controls use these."""

    CHECK_BOX = 18
    SWITCH_WIDTH = 40
    SWITCH_HEIGHT = 22
    SWITCH_KNOB = 16
    SWITCH_KNOB_PRESSED = 20
    """The knob of a switch gets wider while it is pressed."""
    SWITCH_INSET = 3
    """The gap between the knob and the track."""
    SLIDER_HANDLE = 16
    SLIDER_TRACK = 4
    SLIDER_LENGTH = 160
    SCROLL_BAR_IDLE = 2
    """The handle of a scroll bar that can't be dragged."""
    SCROLL_BAR_REST = 6
    SCROLL_BAR_ACTIVE = 8
    """The handle of a scroll bar under the mouse or dragged."""
    STEP_WIDTH = 24
    """The buttons of a spin box."""
    PILL_HEIGHT = 24
    SEGMENT_INSET = 2
    """
    The gap between the frame of a segmented control and its buttons: the border and a pixel. The buttons are as round
    as the frame there (`Radius.MEDIUM - SEGMENT_INSET`), so the thumb follows its outline.
    """
    MENU_TEXT_WIDTH = 320
    """The widest line of the description of a menu item."""
    ACTION_MENU_WIDTH = 380
    ACTION_MENU_HEIGHT = 460
    """The highest an action menu gets before it scrolls."""
    PANE_GRIP_WIDTH = 4
    PANE_GRIP_HEIGHT = 36
    """The grip on the handle between two panes."""
    WINDOW_WIDTH = 1400
    WINDOW_HEIGHT = 900
    """The size the main window opens with, as far as the screen allows."""
    DIALOG_WIDTH = 460
    """The widest a dialog gets: a card, not a page."""
    RAIL = 28
    """The thickness of a tool window rail: its buttons are as wide (left, right) or as high (bottom)."""
    TOOL_HEADER = 28
    """The height of the header of a tool window (its title, its buttons)."""
    TOOL_MINIMUM = 120
    """The smallest a tool window gets in either direction while its side is open."""
    CENTER_MINIMUM = 320
    """The smallest the center (the preview) gets in either direction: the tool windows give way first."""
    BUTTON_MINIMUM = 64
    """The narrowest a button with a text gets."""
    FIELD_WIDTH = 160
    """The width of a text field that has no width of its layout."""
    TEXT_AREA_WIDTH = 200
    COMBO_BOX_WIDTH = 140
    SPIN_BOX_WIDTH = 120
    MENU_WIDTH = 200
    """The narrowest a menu (and its items) gets."""
    ITEM_WIDTH = 100
    """The narrowest an item of a list gets."""
    POPOVER_WIDTH = 360
    """The width a popover takes unless it asks for another."""
    TOOLTIP_WIDTH = 400
    """The widest a tooltip gets; a longer text wraps."""
    PANE_MINIMUM = 160
    """The narrowest the first pane of a `PaneSplit` gets (a list)."""
    PANE_MINIMUM_MAIN = 320
    """The narrowest the second pane of a `PaneSplit` gets (what is picked)."""
    SPLIT_HANDLE = 6
    """The thickness of the handle of a `SplitView`."""
    APP_ICON = 96
    """The icon of the app in *Help > About*."""


class IconSize:
    """The sizes of icons, in px: the same icon is the same size everywhere."""

    SMALL = 14
    """Beside small text: a pill, a chip."""
    MEDIUM = 16
    """In a row of a list or a segmented button."""
    LARGE = 18
    """In a button, a menu item and a tab."""
    XLARGE = 22
    """In the tool window rails and the toolbar."""


class DotSize:
    """The sizes of the dots that mark a state (e.g. the connection of a plate), in px."""

    SMALL = 8
    MEDIUM = 10


class Tip:
    """How long the mouse rests on something before its tooltip shows, in ms."""

    DELAY = 400
    DELAY_LONG = 600
    """For a tooltip that sits on something that has a lot of mouse traffic (a row with buttons in it)."""


class TypeScale:
    """Font sizes relative to the font of the desktop, so the user's choice of size is kept."""

    CAPTION = 0.9
    TITLE = 1.6
    SECTION = 1.3


class UiScale:
    """
    The scale of the whole window, in percent: every size token (spacing, radii, controls, icons, fonts) is multiplied by
    it and rounded to whole pixels (`scaled`). The preview of the plate has its own zoom.
    """

    MINIMUM = 80
    MAXIMUM = 200
    STEP = 10
    DEFAULT = 100

    @classmethod
    def clamp(cls, percent: int) -> int:
        """`percent` on the steps between the minimum and the maximum."""
        stepped = round(percent / cls.STEP) * cls.STEP
        return max(cls.MINIMUM, min(cls.MAXIMUM, stepped))

    @classmethod
    def step(cls, percent: int, steps: int) -> int:
        """`steps` steps larger (or smaller, below 0) than `percent`, within the limits."""
        return cls.clamp(percent + steps * cls.STEP)


def scaled(value: int, percent: int) -> int:
    """A size of the tokens at a scale (`UiScale`), in whole pixels; a size above 0 stays at least 1 px."""
    if value == 0:
        return 0
    return max(1, round(value * percent / 100))


# -- colors ------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class ThemeColors:
    """The color tokens of a theme. `surface` is the window, `raised` a card on it, `sunken` a field."""

    surface: str
    raised: str
    sunken: str
    chrome: str
    """The toolbar, the status bar and the tool window rails."""
    border: str
    """Decorative lines: cards, dividers (no contrast needed)."""
    control_border: str
    """The outline of fields, buttons and switches: 3:1 on surface, raised and sunken."""
    text: str
    text_muted: str
    """Hints and help: 4.5:1 on every surface."""
    placeholder: str
    """The placeholder of a field: text too, 4.5:1 on sunken."""
    accent: str
    accent_hover: str
    on_accent: str
    """Text and icons on an accent background: 4.5:1 on accent and accent_hover."""
    focus: str
    """The outline of the control with the keyboard focus (the accent), 3:1 on every surface it sits on."""
    accent_tint: str
    """The background of a selected item (a row, a menu entry): text keeps 4.5:1 on it."""
    error: str
    warning: str
    success: str
    tone_good: str
    tone_warn: str
    tone_bad: str
    tone_neutral: str
    """The texts of the pills, 4.5:1 on their tinted backgrounds."""
    scrim: str
    """What the window shows over its content while a dialog is open: black at 30 % (`#4d000000`)."""
    canvas: str
    """The area around the plate in the preview."""
    selection: str
    """The outline of the selected objects and the alignment guides in the preview: 3:1 on `canvas`."""
    log_verbose: str
    log_debug: str
    log_received: str
    """The levels of the log that error, warning and success don't cover: text, 4.5:1 on every surface."""


THEMES = {
    # One Dark, as qt_themes' "one_dark_two"
    ThemeMode.DARK: ThemeColors(
        surface="#282c34",
        raised="#2e333d",
        sunken="#21252b",
        chrome="#21252b",
        border="#3b414d",
        control_border="#7a8294",
        text="#e6e6e6",
        text_muted="#a9b1bd",
        placeholder="#8f96a3",
        accent="#61afef",
        accent_hover="#7cbdf2",
        focus="#61afef",
        on_accent="#0d1117",
        accent_tint="#303e4e",
        error="#ef8891",
        warning="#e5c07b",
        success="#98c379",
        tone_good="#98c379",
        tone_warn="#e5c07b",
        tone_bad="#f19ba2",
        tone_neutral="#b1b8c4",
        scrim="#4d000000",
        canvas="#1e2127",
        selection="#ff4fd8",
        log_verbose="#56b6c2",
        log_debug="#61afef",
        log_received="#d19a66",
    ),
    # GitHub light, as qt_themes' "github_light"
    ThemeMode.LIGHT: ThemeColors(
        surface="#f6f8fa",
        raised="#ffffff",
        sunken="#ffffff",
        chrome="#ffffff",
        border="#d0d7de",
        control_border="#818b98",
        text="#1f2328",
        text_muted="#59636e",
        placeholder="#59636e",
        accent="#0969da",
        accent_hover="#0860ca",
        focus="#0969da",
        on_accent="#ffffff",
        accent_tint="#dce8f6",
        error="#cf222e",
        warning="#9a6700",
        success="#1a7f37",
        tone_good="#116329",
        tone_warn="#7d4e00",
        tone_bad="#a40e26",
        tone_neutral="#59636e",
        scrim="#4d000000",
        canvas="#d0d7de",
        selection="#b0007a",
        log_verbose="#1b7c83",
        log_debug="#0969da",
        log_received="#bc4c00",
    ),
}

COLOR_NAMES = tuple(field.name for field in fields(ThemeColors))

TINT_ALPHA = 30
"""How strongly a color tints a background (pills, chips), of 255."""

SURFACES = ("surface", "raised", "sunken", "chrome")
TEXTS = (
    "text",
    "text_muted",
    "error",
    "warning",
    "success",
    "tone_neutral",
    "log_verbose",
    "log_debug",
    "log_received",
)

TEXT_ON: dict[str, tuple[str, ...]] = {
    **{name: SURFACES for name in TEXTS},
    "text": (*SURFACES, "accent_tint"),
    "placeholder": ("sunken",),
    "on_accent": ("accent", "accent_hover"),
}
"""Each text color and the surfaces it is shown on: 4.5:1 on each (WCAG 2.2 AA for text)."""

OUTLINE_ON: dict[str, tuple[str, ...]] = {
    "control_border": ("surface", "raised", "sunken"),
    "focus": SURFACES,
    "accent": SURFACES,
    "selection": ("canvas",),
}
"""Each color of an outline or a mark and what it is drawn on: 3:1 on each (WCAG 2.2 AA for parts of controls)."""

TINTED_TEXT = ("tone_good", "tone_warn", "tone_bad", "tone_neutral")
"""The texts of pills, on a tint of themselves (`Wash.REST`) over each surface: 4.5:1."""


class Layer:
    """
    The alpha of the text color over a surface when the mouse is on it (hover) or presses it. The surface keeps its own
    color, so it works on every background.
    """

    HOVER = 0.08
    PRESS = 0.16


class Wash:
    """The alpha of a hue (a tone) over a surface: the fill of a pill, a chip or a tone box."""

    REST = TINT_ALPHA / 255
    HOVER = 0.24
    PRESS = 0.32
    OUTLINE = 0.5
    """An outline or a handle in the hue, softer than the hue itself."""


# -- contrast ----------------------------------------------------------------------------------------------------


def _rgb(color: str) -> tuple[float, float, float, float]:
    """`#rrggbb` or `#aarrggbb` as channels 0..1 (red, green, blue, alpha)."""
    digits = color.lstrip("#")
    alpha = 1.0
    if len(digits) == 8:
        alpha = int(digits[:2], 16) / 255
        digits = digits[2:]
    red, green, blue = (int(digits[i : i + 2], 16) / 255 for i in (0, 2, 4))
    return red, green, blue, alpha


def blend(color: str, alpha: float, under: str) -> str:
    """`color` at `alpha` over the opaque `under`, as `#rrggbb`."""
    top, bottom = _rgb(color), _rgb(under)
    mixed = (round((top[i] * alpha + bottom[i] * (1 - alpha)) * 255) for i in range(3))
    return "#" + "".join(f"{channel:02x}" for channel in mixed)


def luminance(color: str) -> float:
    """The relative luminance of an opaque color (WCAG 2.2)."""

    def linear(channel: float) -> float:
        return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4

    red, green, blue, _ = _rgb(color)
    return 0.2126 * linear(red) + 0.7152 * linear(green) + 0.0722 * linear(blue)


def contrast(foreground: str, background: str) -> float:
    """The contrast ratio of two opaque colors (1 to 21, WCAG 2.2)."""
    lighter, darker = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)

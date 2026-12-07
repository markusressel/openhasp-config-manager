"""
The design tokens for QML: the singleton `Theme` (`import Ohcm`), with the colors of the current theme, the spacing scale,
the radii, the sizes of controls and type, and the durations of the motion. The numbers are in `gui/domain/tokens.py`. A
new theme changes the colors in place; the bindings of QML follow (and animate where a `Behavior` asks for it).
"""

import html
import re
from typing import Any

from PyQt6.QtCore import QObject, QSettings, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor, QFont, QFontDatabase, QFontInfo, QGuiApplication

from openhasp_config_manager.gui.domain.tokens import (
    BORDER_WIDTH,
    CONTROL_HEIGHT,
    DISABLED_OPACITY,
    FOCUS_WIDTH,
    THEMES,
    DotSize,
    IconSize,
    Layer,
    Motion,
    Radius,
    Size,
    Space,
    ThemeColors,
    ThemeMode,
    Tip,
    TypeScale,
    UiScale,
    Wash,
    scaled,
)

SETTINGS_KEY = "theme"
"""The key the earlier window used, so the theme chosen there carries over."""

SCALE_KEY = "view/ui_scale"
"""The scale of the window in percent (`UiScale`), app-wide."""


def load_scale() -> int:
    """The scale chosen last, 100 % at first (or for a value that is none)."""
    value = QSettings().value(SCALE_KEY, UiScale.DEFAULT)
    try:
        return UiScale.clamp(int(value))
    except (TypeError, ValueError):
        return UiScale.DEFAULT


def load_mode() -> ThemeMode:
    """The theme chosen last, dark at first (or for a value that is none)."""
    value = QSettings().value(SETTINGS_KEY, ThemeMode.DARK.value)
    return ThemeMode(value) if value in ThemeMode._value2member_map_ else ThemeMode.DARK


def code_font_family() -> str:
    """The family of the font of code and logs (the code editor, the logs, keys): Roboto Mono if installed, else the
    fixed font of the desktop."""
    if "Roboto Mono" in QFontDatabase.families():
        return "Roboto Mono"
    return QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont).family()


def colors_of(colors: ThemeColors) -> dict[str, QColor]:
    return {name: QColor(value) for name, value in vars(colors).items()}


class Theme(QObject):
    """See the module. QML reads it as `Theme.colors.text`, `Theme.space.m`, `Theme.fade`."""

    modeChanged = pyqtSignal(arguments=[])
    motionChanged = pyqtSignal(arguments=[])
    scaleChanged = pyqtSignal(arguments=[])

    def __init__(self, mode: ThemeMode | None = None) -> None:
        super().__init__()
        self._mode = load_mode() if mode is None else mode
        self._motion = Motion.enabled
        self._scale = load_scale()
        app = QGuiApplication.instance()
        font = app.font() if isinstance(app, QGuiApplication) else QFont()
        self._font_size = float(QFontInfo(font).pointSizeF()) or 10.0

    # -- the theme ------------------------------------------------------------------------------------------------

    @pyqtProperty(str, notify=modeChanged)
    def mode(self) -> str:
        return self._mode.value

    @pyqtProperty(bool, notify=modeChanged)
    def dark(self) -> bool:
        return self._mode == ThemeMode.DARK

    @pyqtSlot(str)
    def setMode(self, mode: str) -> None:
        """Another theme, kept for the next start."""
        new = ThemeMode(mode)
        QSettings().setValue(SETTINGS_KEY, new.value)
        if new != self._mode:
            self._mode = new
            self.modeChanged.emit()

    @pyqtProperty("QVariantMap", notify=modeChanged)
    def colors(self) -> dict[str, QColor]:
        return colors_of(THEMES[self._mode])

    @pyqtProperty("QVariantMap", constant=True)
    def layer(self) -> dict[str, float]:
        """
        The alpha of the text color over a surface while the mouse is on it (`hover`) or presses it (`press`):
        `Theme.tint(Theme.colors.text, Theme.layer.hover)`.
        """
        return {"hover": Layer.HOVER, "press": Layer.PRESS}

    @pyqtProperty("QVariantMap", constant=True)
    def wash(self) -> dict[str, float]:
        """
        The alpha of a hue over a surface, for the fill of a pill, a chip or a tone box: `rest`, `hover` and `press`
        (for one that can be clicked), and `outline` for its edge: `Theme.tint(hue, Theme.wash.rest)`.
        """
        return {"rest": Wash.REST, "hover": Wash.HOVER, "press": Wash.PRESS, "outline": Wash.OUTLINE}

    # -- sizes ----------------------------------------------------------------------------------------------------
    # every size is multiplied by the scale of the window and rounded to whole pixels

    def _scaled(self, sizes: dict[str, int]) -> dict[str, int]:
        return {name: scaled(value, self._scale) for name, value in sizes.items()}

    @pyqtProperty(int, notify=scaleChanged)
    def scalePercent(self) -> int:
        """The scale of the window in percent (`UiScale`: 80 to 200 in steps of 10)."""
        return self._scale

    @pyqtProperty(float, notify=scaleChanged)
    def scale(self) -> float:
        """The scale of the window as a factor (1.0 at 100 %): the code views multiply their own font size with it."""
        return self._scale / 100

    @pyqtSlot(int)
    def setScale(self, percent: int) -> None:
        """Another scale (put on the steps), kept for the next start."""
        new = UiScale.clamp(percent)
        QSettings().setValue(SCALE_KEY, new)
        if new != self._scale:
            self._scale = new
            self.scaleChanged.emit()

    @pyqtSlot(int)
    def zoomBy(self, steps: int) -> None:
        """`steps` steps of the scale larger, or smaller below 0."""
        self.setScale(UiScale.step(self._scale, steps))

    @pyqtSlot()
    def resetScale(self) -> None:
        self.setScale(UiScale.DEFAULT)

    @pyqtProperty("QVariantMap", notify=scaleChanged)
    def space(self) -> dict[str, int]:
        """The spacing scale on a 4 px grid: `xs` 4, `s` 8, `m` 12, `l` 16, `xl` 24, `xxl` 32, `xxs` 2 (hairlines)."""
        return self._scaled(
            {
                "xxs": Space.XXS,
                "xs": Space.XS,
                "s": Space.S,
                "m": Space.M,
                "l": Space.L,
                "xl": Space.XL,
                "xxl": Space.XXL,
            }
        )

    @pyqtProperty("QVariantMap", notify=scaleChanged)
    def radius(self) -> dict[str, int]:
        """`small` (menu items), `medium` (buttons, fields), `large` (cards), `pill` (chips)."""
        return self._scaled({"small": Radius.SMALL, "medium": Radius.MEDIUM, "large": Radius.LARGE, "pill": Radius.PILL})

    @pyqtProperty("QVariantMap", notify=scaleChanged)
    def iconSize(self) -> dict[str, int]:
        """
        The sizes of icons in px: `small` 14 (beside small text), `medium` 16 (in a row), `large` 18 (in a button) and
        `xlarge` 22 (in the rails and the toolbar).
        """
        return self._scaled(
            {"small": IconSize.SMALL, "medium": IconSize.MEDIUM, "large": IconSize.LARGE, "xlarge": IconSize.XLARGE}
        )

    @pyqtProperty("QVariantMap", notify=scaleChanged)
    def size(self) -> dict[str, int]:
        """
        The sizes in px of the parts of controls: `checkBox`, `switchWidth`, `switchHeight`, `switchKnob`,
        `switchKnobPressed`, `switchInset`, `sliderHandle`, `sliderTrack`, `sliderLength`, `scrollBarIdle`,
        `scrollBarRest`, `scrollBarActive`, `stepWidth`, `pillHeight`, `segmentInset`, `segmentRadius`,
        `menuTextWidth`, `actionMenuWidth`, `actionMenuHeight`, `paneGripWidth`, `paneGripHeight`, `dialogWidth`,
        `rail`, `toolHeader`, `toolMinimum`, `centerMinimum`, `appIcon`, ..., all scaled.
        """
        sizes = self._scaled(
            {
                "checkBox": Size.CHECK_BOX,
                "switchWidth": Size.SWITCH_WIDTH,
                "switchHeight": Size.SWITCH_HEIGHT,
                "switchKnob": Size.SWITCH_KNOB,
                "switchKnobPressed": Size.SWITCH_KNOB_PRESSED,
                "switchInset": Size.SWITCH_INSET,
                "sliderHandle": Size.SLIDER_HANDLE,
                "sliderTrack": Size.SLIDER_TRACK,
                "sliderLength": Size.SLIDER_LENGTH,
                "scrollBarIdle": Size.SCROLL_BAR_IDLE,
                "scrollBarRest": Size.SCROLL_BAR_REST,
                "scrollBarActive": Size.SCROLL_BAR_ACTIVE,
                "stepWidth": Size.STEP_WIDTH,
                "pillHeight": Size.PILL_HEIGHT,
                "segmentInset": Size.SEGMENT_INSET,
                "menuTextWidth": Size.MENU_TEXT_WIDTH,
                "actionMenuWidth": Size.ACTION_MENU_WIDTH,
                "actionMenuHeight": Size.ACTION_MENU_HEIGHT,
                "paneGripWidth": Size.PANE_GRIP_WIDTH,
                "paneGripHeight": Size.PANE_GRIP_HEIGHT,
                "dialogWidth": Size.DIALOG_WIDTH,
                "rail": Size.RAIL,
                "toolHeader": Size.TOOL_HEADER,
                "toolMinimum": Size.TOOL_MINIMUM,
                "centerMinimum": Size.CENTER_MINIMUM,
                "buttonMinimum": Size.BUTTON_MINIMUM,
                "fieldWidth": Size.FIELD_WIDTH,
                "textAreaWidth": Size.TEXT_AREA_WIDTH,
                "comboBoxWidth": Size.COMBO_BOX_WIDTH,
                "spinBoxWidth": Size.SPIN_BOX_WIDTH,
                "menuWidth": Size.MENU_WIDTH,
                "itemWidth": Size.ITEM_WIDTH,
                "popoverWidth": Size.POPOVER_WIDTH,
                "tooltipWidth": Size.TOOLTIP_WIDTH,
                "paneMinimum": Size.PANE_MINIMUM,
                "paneMinimumMain": Size.PANE_MINIMUM_MAIN,
                "splitHandle": Size.SPLIT_HANDLE,
                "appIcon": Size.APP_ICON,
            }
        )
        # concentric with the frame: its radius less the gap, both scaled
        sizes["segmentRadius"] = scaled(Radius.MEDIUM, self._scale) - sizes["segmentInset"]
        return sizes

    @pyqtProperty("QVariantMap", constant=True)
    def windowSize(self) -> dict[str, int]:
        """
        The size the window opens with (`width`, `height`), as far as the screen allows: not scaled, and constant, so a
        new scale doesn't resize the window.
        """
        return {"width": Size.WINDOW_WIDTH, "height": Size.WINDOW_HEIGHT}

    @pyqtProperty("QVariantMap", notify=scaleChanged)
    def dot(self) -> dict[str, int]:
        """The sizes of the dots that mark a state, in px: `small` 8, `medium` 10."""
        return self._scaled({"small": DotSize.SMALL, "medium": DotSize.MEDIUM})

    @pyqtProperty(int, notify=scaleChanged)
    def focusWidth(self) -> int:
        """The width in px of the outline of the focused control, and of a card that is picked or has a problem."""
        return scaled(FOCUS_WIDTH, self._scale)

    @pyqtProperty(int, notify=scaleChanged)
    def borderWidth(self) -> int:
        """Px of the outline of a control, a card or a bar without the focus."""
        return scaled(BORDER_WIDTH, self._scale)

    @pyqtProperty(str, constant=True)
    def codeFont(self) -> str:
        """The family of the font of code and logs: Roboto Mono if installed, else the fixed font of the desktop."""
        return code_font_family()

    @pyqtProperty(float, constant=True)
    def disabledOpacity(self) -> float:
        """The opacity of a control that is switched off."""
        return DISABLED_OPACITY

    @pyqtProperty(int, notify=scaleChanged)
    def controlHeight(self) -> int:
        """Of buttons, fields and choices, so a row of them lines up."""
        return scaled(CONTROL_HEIGHT, self._scale)

    @pyqtProperty("QVariantMap", notify=scaleChanged)
    def fontSize(self) -> dict[str, float]:
        """Point sizes relative to the font of the desktop: `body`, `caption`, `section`, `title`."""
        body = self._font_size * self._scale / 100
        return {
            "body": body,
            "caption": body * TypeScale.CAPTION,
            "section": body * TypeScale.SECTION,
            "title": body * TypeScale.TITLE,
        }

    # -- motion ---------------------------------------------------------------------------------------------------

    @pyqtProperty(bool, notify=motionChanged)
    def motion(self) -> bool:
        """False: every change happens at once (tests, screenshots); the durations are 0 then."""
        return self._motion

    @motion.setter
    def motion(self, on: bool) -> None:
        if on != self._motion:
            self._motion = on
            self.motionChanged.emit()

    @pyqtProperty(int, notify=motionChanged)
    def fade(self) -> int:
        """Ms of a change of the look: a color, a text, a page."""
        return Motion.FADE if self._motion else 0

    @pyqtProperty(int, notify=motionChanged)
    def resize(self) -> int:
        """Ms of something that grows, shrinks or moves: a card, a row that comes or goes."""
        return Motion.RESIZE if self._motion else 0

    @pyqtProperty(int, notify=motionChanged)
    def pulse(self) -> int:
        """Ms of one wave of a placeholder while it waits; 0: it stands still."""
        return Motion.PULSE if self._motion else 0

    @pyqtProperty(int, constant=True)
    def placeholderDelay(self) -> int:
        """Ms a part may take to build before its placeholder shows (a faster build shows none)."""
        return Motion.PLACEHOLDER_DELAY

    @pyqtProperty(int, constant=True)
    def tipDelay(self) -> int:
        """Ms the mouse rests on something before its tooltip shows. The style of the tooltip sets it."""
        return Tip.DELAY

    @pyqtProperty(int, constant=True)
    def tipDelayLong(self) -> int:
        """Ms before the tooltip of something with a lot of mouse traffic shows, e.g. a row with buttons in it."""
        return Tip.DELAY_LONG

    @pyqtSlot(str, result=str)
    def tipMarkup(self, text: str) -> str:
        """A tooltip as rich text: the text escaped, `code` in a monospace font, its line breaks kept."""
        escaped = html.escape(text, quote=False)
        coded = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
        return coded.replace("\n", "<br>")

    @pyqtSlot(str, result=str)
    def resolveMarkup(self, markup: str) -> str:
        """
        Rich text with the theme colors named as `@error` in it as colors (`#ef8891`), and its links in the accent.
        A name that is no color stays as it is.
        """
        colors = self.colors
        link = f'<a style="color: {colors["accent"].name()}" href='

        def color_of(match: re.Match[str]) -> str:
            color = colors.get(match.group(1))
            if color is None:
                return match.group(0)
            return color.name(QColor.NameFormat.HexArgb if color.alpha() < 255 else QColor.NameFormat.HexRgb)

        return re.sub(r"@([a-z_]+)", color_of, markup.replace("<a href=", link))

    def values(self) -> dict[str, Any]:
        """Everything as plain values, for tests."""
        return {"mode": self.mode, "colors": self.colors, "space": self.space, "fade": self.fade}

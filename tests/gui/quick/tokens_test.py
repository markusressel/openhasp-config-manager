"""The design tokens: the colors of both themes keep WCAG AA contrast, and `Theme` hands them to QML."""

import pytest

from openhasp_config_manager.gui.domain.tokens import (
    COLOR_NAMES,
    OUTLINE_ON,
    SURFACES,
    TEXT_ON,
    THEMES,
    TINTED_TEXT,
    Motion,
    ThemeMode,
    Wash,
    blend,
    contrast,
)

TEXT = 4.5
"""WCAG 2.2 AA for normal text."""
OUTLINE = 3.0
"""WCAG 2.2 AA for the parts of controls and graphics (1.4.11)."""


def test_contrast_is_measured_as_wcag_says():
    assert contrast("#000000", "#ffffff") == pytest.approx(21)
    assert contrast("#ffffff", "#ffffff") == pytest.approx(1)
    # the example of the WCAG: #767676 is the lightest gray with 4.5:1 on white
    assert contrast("#767676", "#ffffff") == pytest.approx(4.54, abs=0.01)
    assert blend("#000000", 0.5, "#ffffff") == "#808080"


@pytest.mark.parametrize("mode", list(ThemeMode))
def test_text_colors_have_aa_contrast_on_their_surfaces(mode):
    colors = vars(THEMES[mode])
    low = [
        (text, surface, round(contrast(colors[text], colors[surface]), 2))
        for text, surfaces in TEXT_ON.items()
        for surface in surfaces
        if contrast(colors[text], colors[surface]) < TEXT
    ]
    assert low == []


@pytest.mark.parametrize("mode", list(ThemeMode))
def test_outlines_have_aa_contrast_on_what_they_are_drawn_on(mode):
    colors = vars(THEMES[mode])
    low = [
        (outline, surface, round(contrast(colors[outline], colors[surface]), 2))
        for outline, surfaces in OUTLINE_ON.items()
        for surface in surfaces
        if contrast(colors[outline], colors[surface]) < OUTLINE
    ]
    assert low == []


@pytest.mark.parametrize("mode", list(ThemeMode))
def test_the_texts_of_pills_have_aa_contrast_on_their_tint(mode):
    colors = vars(THEMES[mode])
    low = [
        (tone, surface)
        for tone in TINTED_TEXT
        for surface in SURFACES
        if contrast(colors[tone], blend(colors[tone], Wash.REST, colors[surface])) < TEXT
    ]
    assert low == []


def test_both_themes_name_every_color_and_every_checked_name_is_a_color():
    checked = set(TEXT_ON) | set(OUTLINE_ON) | {name for names in (*TEXT_ON.values(), *OUTLINE_ON.values()) for name in names}
    assert checked <= set(COLOR_NAMES)
    for colors in THEMES.values():
        assert all(value.startswith("#") and len(value) in (7, 9) for value in vars(colors).values())


def test_the_theme_hands_the_tokens_to_qml(qapp, monkeypatch):
    from openhasp_config_manager.gui.quick.theme import Theme

    theme = Theme(ThemeMode.LIGHT)
    assert theme.colors["text"].name() == THEMES[ThemeMode.LIGHT].text
    assert set(theme.colors) == set(COLOR_NAMES)
    # the tests run without motion (`no_motion`)
    assert theme.fade == 0 and theme.resize == 0

    monkeypatch.setattr(Motion, "enabled", True)
    moving = Theme(ThemeMode.DARK)
    assert (moving.fade, moving.resize) == (150, 200)


def test_markup_names_theme_colors_and_styles_its_links(qapp):
    from openhasp_config_manager.gui.quick.theme import Theme

    theme = Theme(ThemeMode.DARK)
    colors = THEMES[ThemeMode.DARK]
    assert theme.resolveMarkup('<font color="@error">x</font> @nothing') == f'<font color="{colors.error}">x</font> @nothing'
    assert theme.resolveMarkup('<a href="x">') == f'<a style="color: {colors.accent}" href="x">'
    assert theme.tipMarkup("a <b> `c`\nd") == "a &lt;b&gt; <code>c</code><br>d"


def test_a_new_theme_is_remembered(qapp, settings):
    from openhasp_config_manager.gui.quick.theme import Theme, load_mode

    Theme(ThemeMode.DARK).setMode("light")

    assert load_mode() == ThemeMode.LIGHT
    assert Theme().mode == "light"


def test_icons_are_drawn_in_the_color_asked_for(qapp):
    from PyQt6.QtCore import QSize
    from PyQt6.QtGui import QColor

    from openhasp_config_manager.gui.quick.icons import IconProvider, parse_icon_id

    assert parse_icon_id("content-save") == ("content-save", "#ffffff")
    assert parse_icon_id("content-save?color=%23ff0000") == ("content-save", "#ff0000")
    with pytest.raises(ValueError):
        parse_icon_id("content-save?color=nothing")

    pixmap, size = IconProvider().requestPixmap("square?color=%23ff0000", QSize(16, 16))
    assert size == QSize(16, 16)
    assert pixmap.toImage().pixelColor(8, 8) == QColor("#ff0000")


def test_the_ui_scale_moves_in_steps_within_its_limits():
    from openhasp_config_manager.gui.domain.tokens import UiScale

    assert [UiScale.step(100, steps) for steps in (1, -1, 0)] == [110, 90, 100]
    assert UiScale.step(200, 1) == 200
    assert UiScale.step(80, -1) == 80
    assert (UiScale.clamp(500), UiScale.clamp(10), UiScale.clamp(134)) == (200, 80, 130)


def test_scaled_sizes_are_whole_pixels():
    from openhasp_config_manager.gui.domain.tokens import scaled

    assert [scaled(32, 150), scaled(6, 150), scaled(4, 110), scaled(1, 80), scaled(0, 200)] == [48, 9, 4, 1, 0]


def test_the_theme_scales_its_sizes_and_remembers_the_scale(qapp):
    from PyQt6.QtCore import QSettings

    from openhasp_config_manager.gui.quick.theme import SCALE_KEY, Theme

    theme = Theme(ThemeMode.DARK)
    body = theme.fontSize["body"]
    assert theme.scalePercent == 100

    theme.zoomBy(5)

    assert theme.scalePercent == 150
    assert (theme.controlHeight, theme.space["l"]) == (48, 24)
    assert theme.size["segmentRadius"] == theme.radius["medium"] - theme.size["segmentInset"]
    assert all(isinstance(value, int) for value in (*theme.space.values(), *theme.size.values(), *theme.iconSize.values()))
    assert theme.fontSize["body"] == pytest.approx(body * 1.5)
    assert Theme(ThemeMode.DARK).scalePercent == 150

    theme.zoomBy(10)
    assert theme.scalePercent == 200

    theme.resetScale()
    assert (theme.scalePercent, theme.controlHeight) == (100, 32)

    QSettings().setValue(SCALE_KEY, "nonsense")
    assert Theme(ThemeMode.DARK).scalePercent == 100

"""The characters of the plate's fonts (`plate_glyphs.py`), and the problems `check` and the GUI report for texts without them."""

import json
from pathlib import Path

import pytest

from openhasp_config_manager.gui.domain.fonts import FontKind, PlateFont, resolve_font
from openhasp_config_manager.gui.domain.problems import Severity, find_problems
from openhasp_config_manager.manager import ConfigManager
from openhasp_config_manager.plate_glyphs import missing_characters, replace_missing, replace_missing_in_value
from openhasp_config_manager.processing.variables import VariableManager
from tests import TestBase
from tests.helpers import copy_test_config

BUILT_IN_24 = PlateFont(24, FontKind.BUILT_IN)
TRUETYPE_20 = PlateFont(20, FontKind.TRUETYPE)
PIXEL = PlateFont(8, FontKind.PIXEL)
# an icon of the firmware (mdi "lightbulb", shifted into the private use area), in every built-in and the TrueType font
ICON = ""


@pytest.mark.parametrize("font", [BUILT_IN_24, TRUETYPE_20, PlateFont(12, FontKind.BUILT_IN)])
def test_the_fonts_of_the_firmware_have_no_en_dash(font):
    # 2026-12-15: "Picnic arrives 10:20–10:40" showed "10:2010:40" in the built-in font 24
    assert missing_characters("Picnic arrives 10:20–10:40", font) == ["–"]
    assert replace_missing("Picnic arrives 10:20–10:40", font).text == "Picnic arrives 10:20-10:40"


@pytest.mark.parametrize("font", [BUILT_IN_24, TRUETYPE_20])
def test_ascii_latin1_the_extras_and_the_icons_are_there(font):
    text = f"Wäsche: 25°C, 3 € • Größe Æ ÿ {ICON}\nline two"
    assert missing_characters(text, font) == []
    assert replace_missing(text, font).text == text
    assert not replace_missing(text, font).changed


def test_the_pixel_font_has_only_ascii():
    replacement = replace_missing("Wäsche 3 € ½", PIXEL)
    # letters without their accents, the rest as in FALLBACKS
    assert replacement.text == "Wasche 3 EUR 1/2"
    assert replacement.missing == ("ä", "€", "½")


def test_fallbacks():
    # ó is in the font, ź becomes z, the em space a space, the zero width space and the emoji nothing
    text = "a—b “c” ‘d’ e… ½ Łódź\u2003x\u200by 🛒!"
    assert replace_missing(text, BUILT_IN_24).text == 'a-b "c" \'d\' e... 1/2 Lódz xy !'


def test_a_font_file_of_the_device_is_not_checked():
    font = PlateFont(20, FontKind.FILE, "arial.ttf")
    assert missing_characters("a–b", font) == []
    assert replace_missing("a–b", font).text == "a–b"


def test_the_options_of_a_btnmatrix_are_a_list():
    value, missing = replace_missing_in_value(["1–2", "3"], BUILT_IN_24)
    assert (value, missing) == (["1-2", "3"], ("–",))
    assert replace_missing_in_value(42, BUILT_IN_24) == (42, ())


def _text_problems(objects, **kwargs):
    return [p for p in find_problems(objects, 480, 320, **kwargs) if "has no" in p.message]


def test_find_problems_reports_a_missing_character_as_an_error_with_the_replacement():
    obj = {"page": 1, "id": 2, "obj": "label", "x": 0, "y": 0, "w": 10, "h": 10, "text": "10:20–10:40"}

    [problem] = _text_problems([obj])

    assert problem.severity == Severity.ERROR
    assert problem.obj is obj
    assert problem.message == (
        "p1b2: text: the font (built-in 24, latin1) has no '–' (U+2013 EN DASH); the plate shows nothing for it. "
        "Use e.g. '10:20-10:40'"
    )


def test_find_problems_uses_the_font_of_the_object():
    def label(**extra):
        return {"page": 1, "id": 2, "obj": "label", "x": 0, "y": 0, "w": 10, "h": 10, "text": "Größe", **extra}

    assert _text_problems([label()]) == []
    assert _text_problems([label(text_font=20)]) == []
    [problem] = _text_problems([label(text_font=8)])
    assert "'ö' (U+00F6" in problem.message and "'ß' (U+00DF" in problem.message
    # a font file of the device: its characters are not known
    assert _text_problems([label(text_font="arial_20", text="a–b")], font_files=["arial.ttf"]) == []
    assert resolve_font("arial_20", ["arial.ttf"]).kind is FontKind.FILE


def _set_charset(cfg_root: Path, value):
    config_file = cfg_root / "devices" / "test_device" / "config.json"
    config = json.loads(config_file.read_text())
    config["openhasp_config_manager"]["device"]["font_charset"] = value
    config_file.write_text(json.dumps(config))


def _manager(cfg_root: Path, output: Path) -> ConfigManager:
    variable_manager = VariableManager(cfg_root)
    variable_manager.read()
    return ConfigManager(cfg_root, output, variable_manager)


class TestFontCharset(TestBase):
    def test_latin1_unless_the_device_sets_one(self, tmp_path):
        cfg_root = copy_test_config(tmp_path)
        (device,) = _manager(cfg_root, tmp_path / "output").analyze()
        assert device.config.openhasp_config_manager.device.font_charset == "latin1"

        _set_charset(cfg_root, "latin1")
        (device,) = _manager(cfg_root, tmp_path / "output").analyze()
        assert device.config.openhasp_config_manager.device.font_charset == "latin1"

    @pytest.mark.parametrize("value", ["cyrillic", "", 1, None])
    def test_a_charset_whose_fonts_are_not_known_is_refused(self, tmp_path, value):
        cfg_root = copy_test_config(tmp_path)
        _set_charset(cfg_root, value)

        with pytest.raises(Exception, match="openhasp_config_manager.device.font_charset must be one of latin1"):
            _manager(cfg_root, tmp_path / "output").analyze()

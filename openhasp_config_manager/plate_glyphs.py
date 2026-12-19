"""
The characters the fonts of the plate can show, and texts with the others replaced. Qt-free.

The plate shows nothing for a character its font doesn't have: "10:20–10:40" in a built-in font is "10:2010:40". The
firmware is built for one character set (`latin1`, `latin2`, `cyrillic`, ...), which decides the characters of its built-in
fonts; it doesn't report which one, so a device says it in its config.json (`openhasp_config_manager.device.font_charset`,
`DEFAULT_FONT_CHARSET` if it doesn't). The characters of each font come from the sources of the firmware
(`plate_glyphs_data.py`, made by `scripts/plate_glyphs.py`).
"""

import bisect
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Iterable, List, Optional, Tuple

from openhasp_config_manager import plate_glyphs_data
from openhasp_config_manager.gui.domain.fonts import FontKind, PlateFont

DEFAULT_FONT_CHARSET = "latin1"
FONT_CHARSETS = tuple(plate_glyphs_data.BUILT_IN)

# the properties whose value the plate shows as text in the font of the object (`text_font`)
TEXT_PROPERTIES = ("text", "options", "value_str")

# what replaces a character a font doesn't have, if the font has all characters of the replacement; tried before the
# letters without their accents (Unicode decomposition), so a character in neither is dropped
FALLBACKS = {
    **dict.fromkeys("‐‑‒–—―−", "-"),
    **dict.fromkeys("‘’‚‛′`", "'"),
    **dict.fromkeys("“”„‟″«»", '"'),
    "‹": "<", "›": ">",
    "…": "...",
    "©": "(c)", "®": "(R)", "™": "TM",
    "¼": "1/4", "½": "1/2", "¾": "3/4",
    # letters that Unicode doesn't decompose
    "Ł": "L", "ł": "l", "Đ": "D", "đ": "d", "Ø": "O", "ø": "o", "Ħ": "H", "ħ": "h", "ı": "i",
    "ẞ": "SS", "ß": "ss", "Æ": "AE", "æ": "ae", "Œ": "OE", "œ": "oe", "Þ": "Th", "þ": "th",
    "€": "EUR", "£": "GBP", "°": "o", "µ": "u", "×": "x", "÷": "/", "•": "-",
    "¢": "c", "¥": "Y", "§": "S", "¶": "P", "·": "-", "¦": "|", "¬": "-",
    # spaces of other widths, and characters without a width (joiners, the variation selector of emoji)
    **dict.fromkeys("           　", " "),
    **dict.fromkeys("­​‌‍⁠︎️﻿", ""),
}


@dataclass(frozen=True)
class Replacement:
    """A text the font can show, and the characters of the original it doesn't have."""
    text: str
    missing: Tuple[str, ...]

    @property
    def changed(self) -> bool:
        return bool(self.missing)


class _Ranges:
    """A set of characters as sorted ranges (first, last)."""

    def __init__(self, ranges: Iterable[Tuple[int, int]]):
        ranges = sorted(ranges)
        self._firsts = [first for first, _ in ranges]
        self._lasts = [last for _, last in ranges]

    def __contains__(self, character: str) -> bool:
        code_point = ord(character)
        index = bisect.bisect_right(self._firsts, code_point) - 1
        return index >= 0 and code_point <= self._lasts[index]


def device_font_files(device) -> List[str]:
    """:return: the names of the files of the device (`Device`) on the plate that can be fonts (`.ttf`, and `.bin` files)"""
    return [file.name for file in [*device.fonts, *device.images] if file.name.endswith((".ttf", ".bin"))]


def check_charset(charset: Any) -> str:
    """:raises ValueError: if the firmware's characters of `charset` are not known"""
    if charset not in FONT_CHARSETS:
        raise ValueError(f"font_charset must be one of {', '.join(FONT_CHARSETS)}, not {charset!r}")
    return charset


@lru_cache(maxsize=None)
def _glyphs(kind: FontKind, size: int, charset: str) -> Optional[_Ranges]:
    if kind is FontKind.BUILT_IN:
        return _Ranges(plate_glyphs_data.BUILT_IN[check_charset(charset)][size])
    if kind is FontKind.TRUETYPE:
        return _Ranges(plate_glyphs_data.TRUETYPE)
    if kind is FontKind.PIXEL:
        return _Ranges(plate_glyphs_data.PIXEL)
    # a font file of the device: its characters are not known (yet)
    return None


def _has(glyphs: _Ranges, character: str) -> bool:
    # control characters are not drawn: a line break is one
    return character < " " or character in glyphs


def missing_characters(text: str, font: PlateFont, charset: str = DEFAULT_FONT_CHARSET) -> List[str]:
    """:return: the characters of the text the font doesn't have, each once, in their order; none for a font file of the device"""
    glyphs = _glyphs(font.kind, font.size, charset)
    if glyphs is None:
        return []
    return list(dict.fromkeys(character for character in text if not _has(glyphs, character)))


def _fallback(character: str, glyphs: _Ranges) -> str:
    """:return: what the plate can show instead of the character: FALLBACKS, else the letter without its accents, else nothing"""
    replacement = FALLBACKS.get(character)
    if replacement is not None and all(_has(glyphs, c) for c in replacement):
        return replacement
    decomposed = "".join(c for c in unicodedata.normalize("NFKD", character) if not unicodedata.combining(c))
    if decomposed and decomposed != character and all(_has(glyphs, c) for c in decomposed):
        return decomposed
    return ""


def replace_missing(text: str, font: PlateFont, charset: str = DEFAULT_FONT_CHARSET) -> Replacement:
    """:return: the text with the characters the font doesn't have replaced (see `FALLBACKS`)"""
    glyphs = _glyphs(font.kind, font.size, charset)
    if glyphs is None:
        return Replacement(text, ())
    missing = missing_characters(text, font, charset)
    if not missing:
        return Replacement(text, ())
    result = "".join(character if _has(glyphs, character) else _fallback(character, glyphs) for character in text)
    return Replacement(result, tuple(missing))


def replace_missing_in_value(value: Any, font: PlateFont, charset: str = DEFAULT_FONT_CHARSET) -> Tuple[Any, Tuple[str, ...]]:
    """
    :param value: the value of a text property (`TEXT_PROPERTIES`): a text, or a list of texts (the `options` of a btnmatrix)
    :return: the value with the characters the font doesn't have replaced, and those characters
    """
    if isinstance(value, str):
        replacement = replace_missing(value, font, charset)
        return replacement.text, replacement.missing
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        replacements = [replace_missing(item, font, charset) for item in value]
        missing = tuple(dict.fromkeys(c for replacement in replacements for c in replacement.missing))
        return [replacement.text for replacement in replacements], missing
    return value, ()


def describe(characters: Iterable[str]) -> str:
    """:return: the characters for a message: "'–' (U+2013 EN DASH)", ..."""
    return ", ".join(f"'{c}' (U+{ord(c):04X} {unicodedata.name(c, 'unnamed')})" for c in characters)

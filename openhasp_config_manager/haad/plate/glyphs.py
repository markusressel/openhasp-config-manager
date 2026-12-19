"""
Texts haad sends to a plate, with the characters the font of their object doesn't have replaced (see `plate_glyphs.py`): the
plate would show nothing for them. Each replacement is logged as a warning, once per object, property and characters.
"""

import logging
from typing import Any, Dict, Iterable, Optional, Set, Tuple

from openhasp_config_manager.gui.domain.fonts import DEFAULT_FONT, PlateFont, resolve_font
from openhasp_config_manager.plate_glyphs import DEFAULT_FONT_CHARSET, TEXT_PROPERTIES, describe, replace_missing_in_value


class GlyphGuard:
    def __init__(self, font_files: Iterable[str], font_charset: str = DEFAULT_FONT_CHARSET,
                 logger: Optional[logging.Logger] = None, plate: str = ""):
        """
        :param font_files: the names of the font files on the plate; without them, a font named by a file is not known
        :param font_charset: the character set the firmware of the plate is built for
        """
        self.font_files = list(font_files)
        self.font_charset = font_charset
        self._logger = logger or logging.getLogger(__name__)
        self._plate = plate
        self._warned: Set[Tuple[str, str, Tuple[str, ...]]] = set()

    def font_of(self, text_font: Any) -> Optional[PlateFont]:
        """
        :param text_font: the `text_font` of an object (None: the default font)
        :return: the font the plate shows its texts in; None if it is not known (a font file, a template, a bound value)
        """
        if text_font is None:
            return DEFAULT_FONT
        if isinstance(text_font, bool) or not isinstance(text_font, (int, float, str)):
            return None
        payload = str(text_font).strip()
        if not (payload.isascii() and payload.isdigit()) and not self.font_files:
            # a font file the plate may have, or a template
            return None
        return resolve_font(text_font, self.font_files)

    def replace(self, object_id: str, properties: Dict[str, Any], text_font: Any) -> Dict[str, Any]:
        """
        :param object_id: the object the properties are for (`p1b2`), for the warning
        :param text_font: the `text_font` of the object (None: the default font)
        :return: the properties with the characters of their texts replaced that the font doesn't have
        """
        if not any(key in properties for key in TEXT_PROPERTIES):
            return properties
        font = self.font_of(properties.get("text_font", text_font))
        if font is None:
            return properties
        result = dict(properties)
        for key in TEXT_PROPERTIES:
            if key not in result:
                continue
            result[key], missing = replace_missing_in_value(result[key], font, self.font_charset)
            if missing and (object_id, key, missing) not in self._warned:
                self._warned.add((object_id, key, missing))
                self._logger.warning(
                    f"Plate {self._plate} {object_id}: {key}: the font ({font.kind.value} {font.size}, {self.font_charset}) has no "
                    f"{describe(missing)}, sending {result[key]!r} instead of {properties[key]!r}"
                )
        return result

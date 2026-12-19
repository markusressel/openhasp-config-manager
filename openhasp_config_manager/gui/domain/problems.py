from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from typing import Dict, Iterable, List, Tuple

from openhasp_config_manager.gui.domain.fonts import resolve_font
from openhasp_config_manager.gui.domain.source.placeholders import placeholder_problems
from openhasp_config_manager.plate_glyphs import DEFAULT_FONT_CHARSET, TEXT_PROPERTIES, describe, replace_missing_in_value
from openhasp_config_manager.plate_glyphs import device_font_files  # noqa: F401 (used by check.py and the GUI)
from openhasp_config_manager.validation.property_values import value_problems
from openhasp_config_manager.validation.jsonl import object_errors


class Severity(StrEnum):
    # something to know, not a problem (e.g. a variable that is not used)
    HINT = "hint"
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True)
class Problem:
    severity: Severity
    # the (rendered) object of the draft the problem is about
    obj: Dict
    message: str


def object_name(obj: Dict) -> str:
    return f"p{obj.get('page')}b{obj.get('id')}"


# x, y, width and height of an object as drawn
Rect = Tuple[float, float, float, float]

# the size an object is drawn with if it has no w or h
DEFAULT_OBJECT_WIDTH = 80
DEFAULT_OBJECT_HEIGHT = 40


_GEOMETRY_DEFAULTS = {"x": 0, "y": 0, "w": DEFAULT_OBJECT_WIDTH, "h": DEFAULT_OBJECT_HEIGHT}


def geometry_value(obj: Dict, key: str) -> float:
    """
    :param key: x, y, w or h
    :return: the value as it is drawn: a number, or the default if the object has none or it is not a number (a template that
        can't be rendered, e.g. because the object it refers to is gone, see `find_problems`)
    """
    return number_or(obj.get(key), _GEOMETRY_DEFAULTS[key])


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def number_or(value, default: float) -> float:
    """:return: the value if it is a number, otherwise the default (e.g. a template that can't be rendered stays a string)"""
    return value if _is_number(value) else default


def object_rect(obj: Dict) -> Rect:
    """:return: where an object is drawn"""
    return geometry_value(obj, "x"), geometry_value(obj, "y"), geometry_value(obj, "w"), geometry_value(obj, "h")


def find_problems(
        objects: List[Dict], screen_width: int, screen_height: int, font_files: Iterable[str] = (),
        font_charset: str = DEFAULT_FONT_CHARSET,
) -> List[Problem]:
    """
    :param objects: the rendered objects of one page
    :param font_files: the names of the font files of the device on the plate, see `device_font_files`
    :param font_charset: the character set the firmware of the plate is built for, see `plate_glyphs.py`
    :return: what is wrong with them, errors first
    """
    font_files = list(font_files)
    result = []
    ids = Counter(obj.get("id") for obj in objects)
    reported_ids = set()
    for obj in objects:
        if ids[obj.get("id")] > 1 and obj.get("id") not in reported_ids:
            # once per id, for its first object
            reported_ids.add(obj.get("id"))
            result.append(Problem(Severity.ERROR, obj, f"{object_name(obj)}: the id is used by {ids[obj.get('id')]} objects"))

        # the same errors stop a deployment
        for message in object_errors(obj):
            result.append(Problem(Severity.ERROR, obj, message))

        for key in obj:
            # the plate takes a value it doesn't know without an error, and does something else with it
            for reason in value_problems(obj, key):
                result.append(Problem(Severity.WARNING, obj, f"{object_name(obj)}: {key}: {reason}"))
        # a text that looks like a placeholder of openHASP (`%ip%`), but isn't replaced
        for reason in placeholder_problems(obj):
            result.append(Problem(Severity.WARNING, obj, f"{object_name(obj)}: text: {reason}"))

        result += _missing_character_problems(obj, font_files, font_charset)

        sides = _sides_outside(object_rect(obj), screen_width, screen_height)
        if sides:
            result.append(Problem(Severity.WARNING, obj, f"{object_name(obj)} is outside of the screen: {sides}"))
    return sorted(result, key=lambda problem: problem.severity != Severity.ERROR)


def _missing_character_problems(obj: Dict, font_files: List[str], font_charset: str) -> List[Problem]:
    """A text with characters the font of the object doesn't have: the plate shows nothing for them."""
    font = resolve_font(obj.get("text_font"), font_files)
    result = []
    for key in TEXT_PROPERTIES:
        if key not in obj:
            continue
        replaced, missing = replace_missing_in_value(obj[key], font, font_charset)
        if missing:
            message = (
                f"{object_name(obj)}: {key}: the font ({font.kind.value} {font.size}, {font_charset}) has no "
                f"{describe(missing)}; the plate shows nothing for {'it' if len(missing) == 1 else 'them'}. Use e.g. {replaced!r}"
            )
            result.append(Problem(Severity.ERROR, obj, message))
    return result


def _sides_outside(rect: Rect, screen_width: int, screen_height: int) -> str:
    """:return: e.g. "left by 4 px, bottom by 20 px", empty if the rect is on the screen"""
    x, y, w, h = rect
    sides = {"left": -x, "top": -y, "right": x + w - screen_width, "bottom": y + h - screen_height}
    return ", ".join(f"{side} by {round(amount)} px" for side, amount in sides.items() if amount > 0)

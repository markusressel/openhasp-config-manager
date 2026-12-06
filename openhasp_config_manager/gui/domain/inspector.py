"""
What the inspector of the selected objects (the Properties view) decides without Qt: which field a property gets, how the
values of the `vars` and `for` of an `!include` are written and checked, and the order of the lines of the Page JSONL.
Ported from the widget window's `property_editor.py` and `jsonl_preview.py`, which keep their own copies until Phase 4
of the move to Qt Quick deletes them.
"""

import json
import keyword
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from openhasp_config_manager.gui.domain.problems import geometry_value, number_or
from openhasp_config_manager.gui.domain.properties import is_color_property
from openhasp_config_manager.processing.jsonl.includes import FOR, INCLUDE_KEYS, VARS
from openhasp_config_manager.validation.property_values import matching_choice, value_choices

EMPTY_TEMPLATE = "{{  }}"
"""What the field of a property starts with when it is switched to a template: the cursor goes between the braces."""

TEMPLATE_CURSOR = len("{{ ")
"""Where the cursor goes in `EMPTY_TEMPLATE`."""

TEXT, NUMBER, SWITCH, CHOICE, COLOR = "text", "number", "switch", "choice", "color"
"""The fields of a literal value of a property (see `field_kind`)."""


def is_template(value: Any) -> bool:
    return isinstance(value, str) and ("{{" in value or "{%" in value)


def shown(value: Any) -> str:
    """A value the way it is written in a file: `true`, `1`, `dots`."""
    return str(value).lower() if isinstance(value, bool) else str(value)


def field_kind(obj_type: Optional[str], key: str, value: Any) -> str:
    """
    The field of the literal value of a property: a list of the values it takes (`CHOICE`), a switch for a bool, a number
    for an int, a color, else a text.
    """
    if value_choices(obj_type, key):
        return CHOICE
    if isinstance(value, bool):
        return SWITCH
    if isinstance(value, int):
        return NUMBER
    if is_color_property(key):
        return COLOR
    return TEXT


def choice_texts(obj_type: Optional[str], key: str, value: Any) -> Tuple[List[str], List[Any], int]:
    """
    :return: the texts of the values a property takes, with what each means, the values, and the index of the current one.
        A value that is none of them stays, first, marked as such.
    """
    choices = value_choices(obj_type, key)
    texts = [f"{shown(choice.value)} \N{EM DASH} {choice.meaning}" for choice in choices]
    values = [choice.value for choice in choices]
    current = matching_choice(choices, value)
    if current is None:
        return [f"{shown(value)} \N{EM DASH} not a value the plate takes"] + texts, [value] + values, 0
    return texts, values, choices.index(current)


def leaf_names(variables: Dict[str, Any], prefix: str = "") -> List[str]:
    """:return: the names of the values of `vars`, with dots for those inside of mappings (`progress_bar.id`)"""
    result = []
    for name, value in variables.items():
        if isinstance(value, dict) and value:
            result += leaf_names(value, f"{prefix}{name}.")
        else:
            result.append(f"{prefix}{name}")
    return result


def value_at(variables: Dict[str, Any], name: str) -> Any:
    """:return: the value of a name of `leaf_names`"""
    value: Any = variables
    for part in name.split("."):
        value = value[part]
    return value


def with_value_at(variables: Dict[str, Any], name: str, value: Any) -> Dict[str, Any]:
    """:return: a copy of the variables with another value for a name of `leaf_names`, in the same order"""
    first, _dot, rest = name.partition(".")
    return {**variables, first: with_value_at(variables[first], rest, value) if rest else value}


def without_value_at(variables: Dict[str, Any], name: str) -> Dict[str, Any]:
    """:return: a copy of the variables without a name of `leaf_names`, and without the mappings that are empty then"""
    first, _dot, rest = name.partition(".")
    result = dict(variables)
    if rest:
        result[first] = without_value_at(variables[first], rest)
        if result[first]:
            return result
    result.pop(first)
    return result


# names that the templates of objects use for objects (`this`, `b4`): a variable with such a name is hidden there
_OBJECT_NAME = re.compile(r"this|b\d+")


def directive_name_error(name: str, directive: Dict[str, Any]) -> Optional[str]:
    """:return: why a name can't be added to `vars` or `for` of the `!include`, None if it can"""
    if not name:
        return "Enter a name."
    if not name.isidentifier() or keyword.iskeyword(name):
        return f"{name} is not a name that templates can use: letters, digits and _, not starting with a digit."
    if _OBJECT_NAME.fullmatch(name):
        return f"{name} is the name of an object in the templates."
    for key in INCLUDE_KEYS:
        if name in directive.get(key, {}):
            return f"{name} is already in {key}."
    return None


def parse_new_directive_value(text: str, key: str) -> Tuple[Any, Optional[str]]:
    """
    :return: the value of a new name of `vars` or `for` as it is written in the `!include` (a template, JSON, or for a var
        a text if it is no JSON), or why it is none
    """
    if is_template(text):
        return text, None
    if key == VARS:
        try:
            return json.loads(text), None
        except ValueError:
            return text, None
    return parse_directive_value(text, key, as_text=False, template=False)


def parse_directive_value(text: str, key: str, as_text: bool, template: bool) -> Tuple[Any, Optional[str]]:
    """
    :param as_text: the value is a text (a var whose value is a text), not JSON
    :param template: the text is a template
    :return: the value of a field of `vars` or `for` as it is written in the `!include`, or why it is none
    """
    if template:
        if not is_template(text):
            return None, "Enter a template, e.g. {{ variable }}."
        return text, None
    if as_text:
        if is_template(text):
            return None, "This is a template: switch to template mode with the { } button."
        return text, None
    try:
        value = json.loads(text)
    except ValueError:
        if key == FOR:
            return None, "Write a JSON list of values, e.g. [1, 2, 3], or use a template."
        return None, 'Write a JSON value, e.g. 12, "a text" or [1, 2], or use a template.'
    if key == FOR and not isinstance(value, list):
        return None, "Write a JSON list of values, e.g. [1, 2, 3], or use a template."
    return value, None


def directive_text(value: Any, as_text: bool) -> str:
    """How a value of `vars` or `for` shows in its field: a template or a text as it is, everything else as JSON."""
    if is_template(value) or as_text:
        return value
    return json.dumps(value, ensure_ascii=False)


def short_value(value: Any, limit: int = 40) -> str:
    """The value of a suggestion of a template field, cut at `limit` characters."""
    text = repr(value)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def sorted_page_objects(objects: Sequence[Dict]) -> List[Dict]:
    """
    The objects of the Page JSONL in their order: by page, id and position. Values that are not numbers (templates that
    can't be rendered) sort like 0, they can't be compared with numbers.
    """
    return sorted(
        objects,
        key=lambda obj: (
            number_or(obj.get("page"), 0),
            number_or(obj.get("id"), 0),
            geometry_value(obj, "y"),
            geometry_value(obj, "x"),
        ),
    )

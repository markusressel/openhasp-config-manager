from typing import Any, Dict, List

import orjson as orjson
from py_range_parse import Range

from openhasp_config_manager.validation import Validator
from openhasp_config_manager.validation.property_values import ALIGN_NAMES, ALIGN_NUMBERS


# where an object is and how large: a value that is no number can't be drawn (e.g. a template with an unknown name, which stays
# as it is written)
GEOMETRY_PROPERTIES = ("x", "y", "w", "h")


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def object_errors(obj: Dict) -> List[str]:
    """
    The errors of a rendered object that `check` reports and that stop a deployment (the rule of both, see `find_problems`).
    :return: one message per error, e.g. `p1b2: x is not a number: {{ nope }}`
    """
    name = f"p{obj.get('page')}b{obj.get('id')}"
    return [
        f"{name}: {key} is not a number: {obj[key]}" for key in GEOMETRY_PROPERTIES if key in obj and not _is_number(obj[key])
    ]


class JsonlObjectValidator(Validator):
    """
    Validates JSONL object definitions.
    """

    def __init__(self):
        self._seen_ids = {}

    def validate(self, data: str):
        for line in data.splitlines():
            input = orjson.loads(line)
            self._validate_object(input)

    def _validate_object(self, input: Dict):
        input_page = input.get("page", None)
        input_id = input.get("id", None)
        self.__remember_page_id_combo(input_page, input_id, input)

        errors = object_errors(input)
        if errors:
            raise AssertionError(errors[0])

        if input_id is not None:
            valid_range = Range(0, 254)
            if not isinstance(input_id, int) or input_id not in valid_range:
                raise AssertionError(f"Object has invalid id '{input_id}', must be in range: {valid_range}")

        input_align = input.get("align", None)
        if input_align is not None:
            valid_align_int_values = list(ALIGN_NUMBERS)
            valid_align_str_values = list(ALIGN_NAMES)
            valid_align_values = valid_align_str_values + valid_align_int_values

            if input_align not in valid_align_values:
                if isinstance(input_align, str):
                    raise AssertionError(
                        f"Invalid 'align' string value: '{input_align}', must be one of: {valid_align_values}"
                    )
                if isinstance(input_align, int):
                    raise AssertionError(
                        f"Invalid 'align' integer value: '{input_align}', must be one of: {valid_align_values}"
                    )

    def __remember_page_id_combo(self, input_page: int, input_id: int, data: Dict):
        if input_page is None or input_id is None:
            raise AssertionError(f"page or id is None: {input_page}, {input_id}")

        key = f"p{input_page}b{input_id}"
        if key in self._seen_ids.keys():
            raise AssertionError(f"Duplicate id detected: {key}, already seen in object: {self._seen_ids[key]}")
        else:
            self._seen_ids[key] = data

"""What the inspector of the Qt Quick window decides without Qt (`gui/domain/inspector.py`)."""

from openhasp_config_manager.gui.domain.inspector import (
    CHOICE,
    COLOR,
    NUMBER,
    SWITCH,
    TEXT,
    choice_texts,
    field_kind,
    sorted_page_objects,
)


def test_the_values_of_a_choice_with_their_meaning_and_the_current_one():
    texts, values, index = choice_texts("label", "mode", "dots")

    assert [text.split(" \N{EM DASH} ")[0] for text in texts] == ["expand", "break", "dots", "scroll", "loop", "crop"]
    assert texts[index].startswith("dots \N{EM DASH} keep the size")
    assert values[index] == "dots"


def test_a_value_of_a_choice_written_another_way_is_found():
    def current(obj_type, key, value):
        _texts, values, index = choice_texts(obj_type, key, value)
        return values[index]

    assert current("label", "mode", "Scroll") == "scroll"
    assert current("obj", "bg_grad_dir10", "1") == 1
    assert current("line", "line_rounded", "on") is True


def test_a_value_the_plate_doesnt_take_stays_first_and_is_marked():
    texts, values, index = choice_texts("label", "mode", "dot")

    assert (len(texts), index, values[0]) == (7, 0, "dot")
    assert texts[0] == "dot \N{EM DASH} not a value the plate takes"
    assert values[3] == "dots"


def test_the_field_of_a_value():
    assert field_kind("label", "mode", "dots") == CHOICE
    assert field_kind("label", "hidden", True) == SWITCH
    assert field_kind("label", "x", 10) == NUMBER
    assert field_kind("label", "bg_color", "#FF0000") == COLOR
    assert field_kind("label", "text", "A") == TEXT
    assert field_kind("label", "x", "10%") == TEXT


def test_the_jsonl_sorts_objects_with_values_that_are_not_numbers():
    # two objects with the same id, one of them with a position that can't be rendered
    objects = [
        {"page": 1, "id": 2, "y": "{{ p1b9.y }}", "x": 1},
        {"page": 1, "id": 2, "y": 5, "x": 1},
        {"page": "{{ nope }}", "id": 1},
    ]

    assert [obj["id"] for obj in sorted_page_objects(objects)] == [1, 2, 2]

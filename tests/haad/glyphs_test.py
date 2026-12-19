"""Texts haad sends with characters the font of their object doesn't have: replaced, with a warning (`haad/plate/glyphs.py`)."""

import json
import logging

from openhasp_config_manager.haad.layout.components import Label, Page
from openhasp_config_manager.haad.page import PageController
from openhasp_config_manager.haad.plate import PlateConfig, Screen
from tests.haad.conftest import PlateUnderTest, page_at
from tests.haad.fakes import FakePlate


class WindowPage(PageController):
    async def build_layout(self) -> Page:
        with Page() as page:
            Label(text="Picnic arrives 10:20–10:40", size=40)
            self.window = Label(entity="sensor.window", size=40)
            # a font file of the plate: its characters are not known
            Label(text="a–b", text_font="arial_20", size=40)
        return page


class OwnedPlate(PlateUnderTest):
    @property
    def plate_config(self) -> PlateConfig:
        return PlateConfig(screen=Screen(width=320, height=240))


def _pushed_texts(plate: FakePlate) -> list:
    return [
        obj.get("text")
        for topic, payload in plate.mqtt if topic.endswith("/command/jsonl")
        for obj in map(json.loads, payload.split("\n"))
    ]


async def test_texts_of_pushed_pages_and_of_bound_objects_are_replaced_with_a_warning(simulator, start_plate, plate, caplog):
    await simulator.ha.trigger_state_change("sensor.window", "08:00–09:00")
    caplog.set_level(logging.WARNING)

    await start_plate(OwnedPlate, pages=[page_at(1, WindowPage)])

    assert "Picnic arrives 10:20-10:40" in _pushed_texts(plate)
    assert "a–b" in _pushed_texts(plate)
    assert "p1b2.text=08:00-09:00" in plate.commands
    assert not any("–" in command for command in plate.commands if command.startswith("p1b2."))
    warnings = [r.getMessage() for r in caplog.records if "has no" in r.getMessage()]
    assert warnings == [
        "Plate test_device p1b1: text: the font (built-in 24, latin1) has no '–' (U+2013 EN DASH), "
        "sending 'Picnic arrives 10:20-10:40' instead of 'Picnic arrives 10:20–10:40'",
        "Plate test_device p1b2: text: the font (built-in 24, latin1) has no '–' (U+2013 EN DASH), "
        "sending '08:00-09:00' instead of '08:00–09:00'",
    ]

    # once per object, property and characters
    caplog.clear()
    await simulator.ha.trigger_state_change("sensor.window", "09:00–10:00")
    await plate.settle()
    assert "p1b2.text=09:00-10:00" in plate.commands
    assert [r for r in caplog.records if "has no" in r.getMessage()] == []


async def test_the_font_of_an_object_from_the_flash_is_not_known(page: PageController, plate: FakePlate):
    label = await page.add_label(obj_id=10)

    await label.set_text("a–b")
    await label.send_properties({"text": "c–d", "text_font": 24})

    assert plate.commands == ["p1b10.text=a–b", "p1b10.text=c-d", "p1b10.text_font=24"]

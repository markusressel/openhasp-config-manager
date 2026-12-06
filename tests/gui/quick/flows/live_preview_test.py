"""
Flows of the whole window: Live preview with the fake broker, turned on from the bar of the tabs and from the Devices
view, edits sent to the plate, refused beyond `MAX_LIVE_PREVIEWS`. The widget window checks the same in
`live_preview_test.py` and `plates_test.py`.
"""

from PyQt6.QtCore import Qt

from openhasp_config_manager.gui.domain import live_preview
from tests.gui.quick.flows.conftest import shot
from tests.gui.quick.shared.part_tabs_test import OTHER_DEVICE
from tests.helpers import TEST_DEVICE


def _title(editor):
    return next(obj for obj in editor.page_objects if obj.get("id") == 1)


def test_live_preview_from_the_tabs_bar_sends_the_page_and_the_edits(ui, sent):
    # WHEN: the switch in the bar of the tabs
    ui.click("livePreview")

    # THEN: the page goes to the plate; the switch, the tab, the Devices row and the Plate menu say so
    ui.wait_until(lambda: ("set_page", 1) in sent.calls(TEST_DEVICE))
    assert ui.app.plates.is_live(TEST_DEVICE)
    assert ui.item("livePreview").property("checked")
    assert dict(ui.app.tabs.model.rows)[f"dev:{TEST_DEVICE}"]["live"]
    assert dict(ui.app.devices.rows.rows)[TEST_DEVICE]["live"]
    assert ui.app.commands.checkedMap["plate.live"]
    ui.grab(shot("live_preview"))

    # WHEN: a property typed in
    sent.clear()
    editor = ui.app.tabs.editor
    ui.app.commands.trigger("edit_mode")
    editor.select([_title(editor)])
    ui.click("field_text")
    ui.key(Qt.Key.Key_End)
    ui.type("X")

    # THEN: only the change is sent
    ui.wait_until(lambda: ("jsonl", {"page": 1, "id": 1, "text": "TitleX"}) in sent.calls(TEST_DEVICE))

    # WHEN: off again from the switch (the question to restore the plate: no)
    sent.clear()
    ui.click("livePreview")
    assert not ui.app.plates.is_live(TEST_DEVICE)
    assert not ui.item("livePreview").property("checked")
    # asked whether to restore the plate; no: nothing more is sent
    assert ui.app.asker.titles == ["Live preview off"]
    assert sent.calls(TEST_DEVICE) == []


def test_live_preview_from_devices_and_refused_beyond_the_limit(make_window, sent, monkeypatch):
    monkeypatch.setattr(live_preview, "MAX_LIVE_PREVIEWS", 1)
    ui = make_window()
    ui.click(f"device_{OTHER_DEVICE}")
    ui.wait_until(lambda: ui.app.tabs.activeId == f"dev:{OTHER_DEVICE}" and ui.app.tabs.editor.session is not None)

    # WHEN: the button of the row of the other device
    ui.click(f"deviceLive_{OTHER_DEVICE}")
    # THEN
    ui.wait_until(lambda: ui.app.plates.is_live(OTHER_DEVICE))
    assert ui.item("livePreview").property("checked")

    # WHEN: the test device too, from its tab
    ui.click(f"tab_dev:{TEST_DEVICE}")
    ui.click("livePreview")

    # THEN: refused, the switch goes back, the other one keeps running
    assert not ui.app.plates.is_live(TEST_DEVICE)
    assert ui.app.plates.is_live(OTHER_DEVICE)
    assert not ui.item("livePreview").property("checked")
    assert not dict(ui.app.devices.rows.rows)[TEST_DEVICE]["live"]
    assert ui.app.asker.titles == ["Live preview"]
    assert sent.calls(TEST_DEVICE) == []

"""
The state file of the window in Qt Quick (`window/state_file.py`), without a window: the format is the one of the widget
window (`gui/domain/gui_state.py`, tested in `tests/gui/gui_state_test.py`); here what the window puts into it.
"""

from pathlib import Path

import pytest

from openhasp_config_manager.gui.domain.gui_state import SCHEMA_VERSION
from tests import TestBase
from tests.gui.helpers import gui_state, wait_until
from tests.gui.quick.shared.helpers import find_object, open_device
from tests.gui.quick.shared.part_tabs_test import OTHER_DEVICE, two_devices
from tests.helpers import DEVICE_DIR, TEST_DEVICE


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    return two_devices(tmp_path).resolve()


@pytest.fixture
def app(make_app, cfg_root):
    return make_app(cfg_root, state_file=True)


class TestStateFile(TestBase):
    def test_describes_the_tabs_the_device_and_the_draft_of_the_active_tab(self, app, cfg_root):
        # WHEN
        open_device(app, OTHER_DEVICE)
        open_device(app, TEST_DEVICE)
        editor = app.tabs.editor
        editor.set_edit_mode(True)
        editor.go_to_page(2)
        session = app.tabs.session
        editor.select([find_object(session, 5)])
        session.set_source_value(find_object(session, 5), "x", 11)

        # THEN
        wait_until(lambda: (gui_state(cfg_root).get("device") or {}).get("draft", {}).get("modified"))
        state = gui_state(cfg_root)
        assert state["schema"] == SCHEMA_VERSION and state["running"] is True
        assert state["config_dir"] == str(cfg_root)
        assert state["devices"] == [OTHER_DEVICE, TEST_DEVICE]
        assert [(tab["kind"], tab["device"], tab["unsaved"]) for tab in state["tabs"]] == [
            ("device", OTHER_DEVICE, False),
            ("device", TEST_DEVICE, True),
        ]
        assert state["active_tab"] == 1
        device = state["device"]
        assert (
            device["name"] == TEST_DEVICE
            and device["cmd"] == "boot.cmd"
            and device["edit_mode"] is True
            and device["page"] == 2
        )
        assert [obj["file"] for obj in device["selection"]] == [f"{DEVICE_DIR}/other.jsonl"]
        # as the widget window says it without open files (its Code view starts in Rendered)
        assert state["editor"] == {"mode": "rendered", "current": None, "files": []}
        assert state["connection"]["state"] == app.plates.active_connection.status.link.value
        assert state["files_changed_on_disk"] == [] and state["load_error"] is None

    def test_a_part_tab_and_the_last_operation(self, app, cfg_root):
        # GIVEN
        open_device(app, TEST_DEVICE)

        # WHEN
        app.tabs.edit_part((cfg_root / "common" / "parts" / "tile.jsonl").resolve())
        app.status.succeeded.emit("Saved")

        # THEN
        wait_until(lambda: len(gui_state(cfg_root).get("tabs", [])) == 2)
        state = gui_state(cfg_root)
        part = state["tabs"][1]
        assert part["kind"] == "part" and part["part"] == "common/parts/tile.jsonl" and part["instance"]
        assert state["device"]["part_mode"] is not None
        assert state["last_operation"]["ok"] is True and state["last_operation"]["message"] == "Saved"

    def test_the_images_of_the_plates_come_from_the_preview(self, app, cfg_root, monkeypatch):
        # GIVEN: a preview that paints (until Phase 2 it gives no image)
        rendered = []

        def render_png(editor):
            rendered.append(editor)
            return b"\x89PNG fake"

        monkeypatch.setattr(app.preview, "render_png", render_png)

        # WHEN
        open_device(app, TEST_DEVICE)

        # THEN: the image of the active tab, and the one of its device
        wait_until(lambda: (gui_state(cfg_root).get("device") or {}).get("preview"))
        folder = cfg_root / ".openhasp-config-manager"
        assert (folder / "preview.png").read_bytes() == b"\x89PNG fake"
        assert (folder / "preview" / TEST_DEVICE / "current.png").exists()
        assert rendered and rendered[0] is app.tabs.editor

    def test_the_last_state_says_the_window_is_closed(self, app, cfg_root):
        open_device(app, TEST_DEVICE)

        app.shutdown()

        assert gui_state(cfg_root)["running"] is False

    def test_the_last_state_is_written_after_watching_stopped(self, app, cfg_root, monkeypatch):
        # a write while the watcher stops is an event its thread reads after it was told to stop (a watchdog error)
        open_device(app, TEST_DEVICE)
        order = []
        for name, owner in [("watching", app.config), ("state file", app.state_file)]:
            stop = owner.stop
            monkeypatch.setattr(owner, "stop", lambda stop=stop, name=name: (order.append(name), stop()))

        app.shutdown()

        assert order == ["watching", "state file"]

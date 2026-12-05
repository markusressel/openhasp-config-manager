"""
The connections and Live preview of the open devices (`Plates`): one per device, also while its tab is in the background.
Ported from `tests/gui/plates_test.py` (what isn't about the widgets of the Devices panel or the status bar).
"""

from pathlib import Path

import pytest

from openhasp_config_manager.gui.domain.connection import LinkState
from tests import TestBase
from tests.gui.helpers import wait_until
from tests.gui.quick.shared.helpers import open_device
from tests.helpers import DEVICE_DIR, TEST_CFG_ROOT, TEST_DEVICE, copy_test_config

OTHER_DEVICE = "other_device"

BOOT_CMD = "run L:/common_shared.jsonl\nrun L:/page.jsonl\n"

# both devices run it
SHARED_JSONL = '{"page": 2, "id": 1, "obj": "label", "x": 10, "text": "shared"}\n'

PAGE_JSONL = '{"page": 9, "id": 1, "obj": "label", "x": 1, "text": "own"}\n'


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    config = (TEST_CFG_ROOT / DEVICE_DIR / "config.json").read_text()
    files = {"common/shared.jsonl": SHARED_JSONL}
    for device in [TEST_DEVICE, OTHER_DEVICE]:
        files.update(
            {
                f"devices/{device}/config.json": config,
                f"devices/{device}/boot.cmd": BOOT_CMD,
                f"devices/{device}/page.jsonl": PAGE_JSONL,
            }
        )
    return copy_test_config(tmp_path, files)


@pytest.fixture
def app(make_app, cfg_root):
    """Both devices open, the other one in the active tab."""
    app = make_app(cfg_root)
    for name in [TEST_DEVICE, OTHER_DEVICE]:
        open_device(app, name)
    return app


def _session(app, name: str):
    return app.drafts.sessions[app.tabs.find(name).session_key]


def _object(app, name: str, page: int):
    session = _session(app, name)
    return next(obj for objects in session.working_objects.values() for obj in objects if obj.get("page") == page)


def _start_live_preview(app, sent, name: str, page: int):
    tab = app.tabs.find(name)
    tab.editor.set_page(page)
    app.plates.setLive(name, True)
    wait_until(lambda: sent.calls(name) and sent.calls(name)[-1] == ("set_page", page) and not tab.editor.busy.busy)


@pytest.fixture(autouse=True)
def _live_off(app):
    """Live preview of a test ends with it (the connections close silently)."""
    yield
    for name in app.plates.names:
        app.plates.link(name).stop_live_preview()


class TestConnections(TestBase):
    def test_both_devices_are_connected_at_once_and_the_status_follows_the_active_tab(self, app, broker):
        # WHEN
        for name in [TEST_DEVICE, OTHER_DEVICE]:
            broker.client(name).listeners[0](True, None)
        broker.report(TEST_DEVICE, "LWT", "online")
        broker.report(OTHER_DEVICE, "state/page", "3")

        # THEN
        plates = app.plates
        wait_until(lambda: plates.get(TEST_DEVICE).status.link == LinkState.PLATE_ONLINE)
        wait_until(lambda: plates.get(OTHER_DEVICE).status.link == LinkState.PLATE_UNKNOWN)
        assert plates.get(OTHER_DEVICE).status.page == 3
        assert plates.activeStatus["text"] == "No status from plate"
        assert plates.activeStatus["page"] == 3
        row = dict(app.tabs.model.rows)[f"dev:{TEST_DEVICE}"]
        assert row["severity"] == "ok" and "The plate is connected" in row["tooltip"]

        # WHEN
        app.tabs.activate(f"dev:{TEST_DEVICE}")

        # THEN
        assert plates.activeStatus["text"] == "Online"

    def test_closing_a_tab_closes_its_connection(self, app, broker):
        # GIVEN
        client = broker.client(OTHER_DEVICE)

        # WHEN
        app.tabs.close_device(OTHER_DEVICE)

        # THEN
        wait_until(lambda: client.closed)
        assert app.plates.names == [TEST_DEVICE]
        assert not broker.client(TEST_DEVICE).closed
        # the device stays in the Devices list, closed
        assert [(row.device, row.is_open) for row in app.plates.rows()] == [(OTHER_DEVICE, False), (TEST_DEVICE, True)]

    def test_a_plate_that_went_offline_gets_its_pages_in_full_again(self, app, broker, sent):
        # GIVEN
        _start_live_preview(app, sent, OTHER_DEVICE, 9)
        broker.client(OTHER_DEVICE).listeners[0](True, None)
        sent.clear()

        # WHEN: e.g. it restarted
        broker.report(OTHER_DEVICE, "LWT", "offline")
        wait_until(lambda: app.plates.get(OTHER_DEVICE).status.link == LinkState.PLATE_OFFLINE)
        app.tabs.editor.go_to_page(9)

        # THEN
        wait_until(lambda: sent.calls(OTHER_DEVICE)[-1:] == [("set_page", 9)])
        assert sent.calls(OTHER_DEVICE)[0] == ("clear_page", 9)


class TestLivePreviewPerDevice(TestBase):
    def test_live_preview_keeps_running_in_a_background_tab(self, app, sent):
        # GIVEN
        _start_live_preview(app, sent, OTHER_DEVICE, 9)
        app.tabs.activate(f"dev:{TEST_DEVICE}")
        sent.clear()

        # WHEN
        _session(app, OTHER_DEVICE).set_source_value(_object(app, OTHER_DEVICE, 9), "x", 20)

        # THEN
        assert app.plates.is_live(OTHER_DEVICE)
        wait_until(lambda: sent.calls(OTHER_DEVICE) == [("jsonl", {"page": 9, "id": 1, "x": 20})])
        assert sent.calls(TEST_DEVICE) == []

    def test_an_edit_of_a_shared_file_in_one_tab_is_sent_to_the_plate_of_the_other(self, app, sent):
        # GIVEN: Live preview on the other device, in the background
        _start_live_preview(app, sent, OTHER_DEVICE, 2)
        app.tabs.activate(f"dev:{TEST_DEVICE}")
        sent.clear()

        # WHEN: the shared file is edited in the tab of the test device
        app.tabs.session.set_source_value(_object(app, TEST_DEVICE, 2), "x", 30)

        # THEN
        wait_until(lambda: sent.calls(OTHER_DEVICE) == [("jsonl", {"page": 2, "id": 1, "x": 30})])
        assert sent.calls(TEST_DEVICE) == []

    def test_live_preview_is_refused_beyond_the_limit_and_names_the_others(self, app, sent, monkeypatch):
        # GIVEN: a limit of one device, which has Live preview on
        from openhasp_config_manager.gui.domain import live_preview

        monkeypatch.setattr(live_preview, "MAX_LIVE_PREVIEWS", 1)
        _start_live_preview(app, sent, OTHER_DEVICE, 9)

        # WHEN
        app.plates.setLive(TEST_DEVICE, True)

        # THEN
        assert not app.plates.is_live(TEST_DEVICE)
        assert app.plates.is_live(OTHER_DEVICE)
        [(title, message)] = app.asker.asked
        assert title == "Live preview" and OTHER_DEVICE in message
        assert sent.calls(TEST_DEVICE) == []


class TestRows(TestBase):
    def test_a_row_per_device_with_its_plate(self, app, broker, sent):
        # GIVEN
        broker.client(TEST_DEVICE).listeners[0](False, ConnectionRefusedError("refused"))
        rows_changed = []
        app.plates.rowsChanged.connect(lambda: rows_changed.append(True))

        # WHEN
        app.plates.setLive(OTHER_DEVICE, True)
        wait_until(lambda: sent.calls(OTHER_DEVICE))
        app.plates.get(OTHER_DEVICE).page_out_of_sync(4)

        # THEN
        wait_until(lambda: app.plates.rows()[1].connection.error is not None)
        rows = app.plates.rows()
        assert [row.device for row in rows] == [OTHER_DEVICE, TEST_DEVICE]
        assert rows[0].connection.out_of_sync_pages == {4}
        assert rows[1].connection.link == LinkState.BROKER_UNREACHABLE
        assert [row.live for row in rows] == [True, False]
        assert rows_changed

    def test_the_screen_of_a_device_is_remembered(self, app):
        # GIVEN
        changed = []
        app.plates.screenStateChanged.connect(changed.append)

        # WHEN
        app.plates.set_screen(OTHER_DEVICE, 40, False)

        # THEN
        assert app.plates.screen(OTHER_DEVICE) == (40, False)
        assert app.plates.screen(TEST_DEVICE) == (100, True)
        assert changed == [OTHER_DEVICE]

    def test_sending_of_any_tab_of_a_device_shows_in_its_connection(self, app):
        # GIVEN
        editor = app.tabs.editor
        connection = app.plates.get(OTHER_DEVICE)

        # WHEN
        app.plates.set_sending(OTHER_DEVICE, editor, True)
        app.plates.set_sending(OTHER_DEVICE, "controls", True)
        app.plates.set_sending(OTHER_DEVICE, editor, False)

        # THEN
        assert connection.status.sending is True

        # WHEN
        app.plates.set_sending(OTHER_DEVICE, "controls", False)

        # THEN
        assert connection.status.sending is False

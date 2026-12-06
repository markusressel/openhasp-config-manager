"""
What the window in Qt Quick puts into the state file (`.openhasp-config-manager/gui-state.json` and the images next to
it) that `state_file_test.py` doesn't check and the widget window's tests did (`tests/gui/disk_changes_test.py`
`TestGuiStateFile`, `tests/gui/part_tabs_test.py` `TestTabsInTheStateFile`, `tests/gui/device_tabs_test.py`): the whole
window, so the images are those of the preview.
"""

from pathlib import Path

import pytest
from PyQt6.QtGui import QImage

from tests.gui.helpers import gui_state
from tests.gui.quick.shared.helpers import find_object
from tests.gui.quick.shared.part_tabs_test import OTHER_DEVICE, PAGE_JSONL, two_devices
from tests.helpers import DEVICE_DIR, TEST_DEVICE, create_config_manager

FOLDER = ".openhasp-config-manager"
PREVIEWS = f"{FOLDER}/preview"


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    return two_devices(tmp_path).resolve()


@pytest.fixture
def make_window(async_loop, broker, sent, make_ui, cfg_root):
    """`make_window(open=TEST_DEVICE)`: the window on `cfg_root`, writing the state file, with the tab of a device open."""

    def make(open=TEST_DEVICE):
        ui = make_ui(config_manager=create_config_manager(cfg_root), state_file=True)
        if open is not None:
            _open(ui, open)
        return ui

    return make


@pytest.fixture
def ui(make_window):
    return make_window()


def _open(ui, name: str):
    ui.app.tabs.openDevice(name)
    ui.wait_until(lambda: ui.app.tabs.active.name == name and ui.app.tabs.editor.session is not None)
    ui.settle()


def _write(ui, path: Path, text: str):
    """Writes a file as another program does, and tells the window as its watcher would."""
    path.write_text(text)
    ui.app.config.changedOnDisk.emit({path.resolve()})
    ui.settle()


def _device(cfg_root: Path) -> dict:
    return gui_state(cfg_root).get("device") or {}


def test_the_device_follows_the_active_tab(ui, cfg_root):
    # GIVEN
    _open(ui, OTHER_DEVICE)
    ui.wait_until(lambda: _device(cfg_root).get("name") == OTHER_DEVICE)

    # WHEN
    ui.click(f"tab_dev:{TEST_DEVICE}")

    # THEN
    ui.wait_until(lambda: _device(cfg_root).get("name") == TEST_DEVICE)
    assert gui_state(cfg_root)["active_tab"] == 0


def test_the_state_describes_what_is_open(ui, cfg_root):
    # GIVEN
    editor = ui.app.tabs.editor
    editor.set_edit_mode(True)
    title = find_object(ui.app.tabs.session, 1)

    # WHEN
    editor.select([title])

    # THEN
    ui.wait_until(lambda: _device(cfg_root).get("selection"))
    state = gui_state(cfg_root)
    assert state["running"] is True
    assert state["devices"] == [OTHER_DEVICE, TEST_DEVICE]
    device = state["device"]
    assert (device["name"], device["page"], device["pages"], device["edit_mode"]) == (TEST_DEVICE, 1, [1, 2], True)
    [selected] = device["selection"]
    assert (selected["name"], selected["file"], selected["line"]) == ("p1b1", f"{DEVICE_DIR}/page.jsonl", 1)
    assert selected["rendered"]["x"] == 10 and selected["source"]["x"] == 10
    assert state["check_command"] == f"openhasp-config-manager check -c {cfg_root} --json"
    assert device["draft"] == {"modified": False, "files": []}
    assert state["load_error"] is None


def test_the_state_reports_the_draft_and_changes_on_disk(ui, cfg_root):
    # WHEN: a change of the draft, and the file changes on disk
    session = ui.app.tabs.session
    session.set_source_value(find_object(session, 1), "x", 20)
    page = cfg_root / DEVICE_DIR / "page.jsonl"
    _write(ui, page, PAGE_JSONL.replace('"x": 10', '"x": 77'))

    # THEN
    ui.wait_until(lambda: gui_state(cfg_root).get("files_changed_on_disk"))
    state = gui_state(cfg_root)
    assert state["files_changed_on_disk"] == [f"{DEVICE_DIR}/page.jsonl"]
    assert state["device"]["draft"]["modified"] is True
    assert state["device"]["draft"]["files"][0]["changed"] == ["p1b1"]


def test_the_state_reports_why_a_file_can_not_be_loaded(ui, cfg_root):
    # WHEN
    _write(ui, cfg_root / DEVICE_DIR / "page.jsonl", '{"page": 1, "id": }')

    # THEN
    ui.wait_until(lambda: gui_state(cfg_root).get("load_error"))
    state = gui_state(cfg_root)
    assert "page.jsonl" in state["load_error"]["message"]
    assert state["last_operation"]["ok"] is False


def test_the_state_has_an_image_of_the_preview_that_follows_changes_on_disk(ui, cfg_root):
    # GIVEN
    ui.wait_until(lambda: _device(cfg_root).get("preview"))
    state = gui_state(cfg_root)
    image = QImage(str(cfg_root / state["device"]["preview"]["file"]))
    assert (image.width(), image.height()) == (state["device"]["screen"]["width"], state["device"]["screen"]["height"])
    assert state["preview_command"] == f"openhasp-config-manager preview -c {cfg_root}"
    loaded = state["device"]["loaded"]
    before = image.copy()

    # WHEN
    _write(ui, cfg_root / DEVICE_DIR / "page.jsonl", PAGE_JSONL.replace('"x": 10', '"x": 200'))

    # THEN: the state says it read the file, and the image shows it
    ui.wait_until(lambda: _device(cfg_root)["loaded"] > loaded)
    ui.wait_until(lambda: QImage(str(cfg_root / _device(cfg_root)["preview"]["file"])) != before)


def test_the_state_says_when_the_window_is_closed_and_the_image_goes(ui, cfg_root):
    # GIVEN
    ui.wait_until(lambda: (cfg_root / FOLDER / "preview.png").exists())

    # WHEN
    ui.app.shutdown()

    # THEN
    assert gui_state(cfg_root)["running"] is False
    assert not (cfg_root / FOLDER / "preview.png").exists()


def test_the_state_lists_the_tabs_with_an_image_of_each_device(ui, cfg_root):
    # GIVEN: a change in the tab of the pages, a part tab on the second instance, and the active tab of another device
    tabs = ui.app.tabs
    session = tabs.session
    session.set_source_value(find_object(session, 5), "x", 11)
    tile = (cfg_root / "common" / "parts" / "tile.jsonl").resolve()
    second = session.part_instances(tile)[1]
    tabs.edit_part(tile, second, session)
    ui.settle()
    _open(ui, OTHER_DEVICE)

    # THEN
    ui.wait_until(lambda: [tab["preview"] is not None for tab in gui_state(cfg_root).get("tabs", [])] == [True] * 3)
    state = gui_state(cfg_root)
    connection = ui.app.plates.get(TEST_DEVICE).status.link.value
    image = {"file": f"{PREVIEWS}/{TEST_DEVICE}/current.png", "updated": state["tabs"][0]["preview"]["updated"]}
    assert state["tabs"][:2] == [
        {
            "kind": "device",
            "device": TEST_DEVICE,
            "part": None,
            "instance": None,
            "alone": False,
            "page": 1,
            "connection": connection,
            "live_preview": False,
            "unsaved": True,
            "preview": image,
        },
        {
            "kind": "part",
            "device": TEST_DEVICE,
            "part": "common/parts/tile.jsonl",
            "instance": session.describe_instance(second),
            "alone": False,
            "page": 1,
            "connection": connection,
            "live_preview": False,
            "unsaved": False,
            "preview": image,
        },
    ]
    assert state["tabs"][2]["preview"]["file"] == f"{PREVIEWS}/{OTHER_DEVICE}/current.png"

    # THEN: the keys of before are about the active tab, and its image is `preview.png` too
    assert state["active_tab"] == 2
    assert state["device"]["name"] == OTHER_DEVICE
    assert state["device"]["preview"]["file"] == f"{FOLDER}/preview.png"
    assert (cfg_root / state["device"]["preview"]["file"]).read_bytes() == (
        cfg_root / state["tabs"][2]["preview"]["file"]
    ).read_bytes()

    # WHEN: the last tab of the other device is closed
    tabs.close(tabs.active.id)

    # THEN: its image is removed
    ui.wait_until(lambda: gui_state(cfg_root)["active_tab"] == 1)
    assert not (cfg_root / PREVIEWS / OTHER_DEVICE).exists()
    assert (cfg_root / PREVIEWS / TEST_DEVICE / "current.png").exists()
    assert gui_state(cfg_root)["device"]["part_mode"]["part"] == "common/parts/tile.jsonl"


def test_the_state_lists_the_devices_sorted(ui, cfg_root):
    from openhasp_config_manager.gui.quick.window.state_file import collect_gui_state

    # the devices in the order the folders are read, which is any order
    ui.app.config.devices = sorted(ui.app.config.devices, key=lambda device: device.name, reverse=True)

    assert collect_gui_state(ui.app)["devices"] == [OTHER_DEVICE, TEST_DEVICE]


def test_images_of_an_earlier_run_are_removed_on_start(make_window, cfg_root):
    # GIVEN: the image of a device of an earlier run, and one of the `preview` command
    folder = cfg_root / PREVIEWS / OTHER_DEVICE
    folder.mkdir(parents=True)
    (folder / "current.png").write_bytes(b"old")
    (folder / "page_1.png").write_bytes(b"old")

    # WHEN
    make_window(open=None)

    # THEN
    assert [path.name for path in folder.iterdir()] == ["page_1.png"]

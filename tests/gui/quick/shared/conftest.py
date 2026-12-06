"""The backends of the Qt Quick window that hold shared state, without a window: an `EditorState` of the test device."""

import pytest

from openhasp_config_manager.gui.domain.draft.files import load_device
from openhasp_config_manager.gui.domain.draft.session import PlateSession
from openhasp_config_manager.openhasp_client.openhasp import OpenHaspClient
from tests.gui.quick.support.editor_files import EDITOR_JSONL, _Plate
from tests.gui.quick.support.dialogs import FakeDialogs
from tests.helpers import DEVICE_DIR, copy_test_config, create_config_manager


@pytest.fixture
def plate(monkeypatch) -> _Plate:
    """Records what is sent to the plate (no MQTT)."""
    plate = _Plate()

    def recording(name):
        async def method(client, *args):
            plate.record(name, *args)

        return method

    for name in ["clear_page", "jsonl", "set_page", "delete_object_id", "restore_from_files"]:
        monkeypatch.setattr(OpenHaspClient, name, recording(name))
    return plate


@pytest.fixture
def dialogs() -> FakeDialogs:
    return FakeDialogs()


@pytest.fixture
def editor_files():
    """:return: the files the test writes into the config directory: path -> content (classes override it)"""
    return {"devices/test_device/editor.jsonl": EDITOR_JSONL}


@pytest.fixture
def boot_cmd():
    """:return: the startup script of the device (classes override it)"""
    return "run L:/home_page.jsonl\nrun L:/editor.jsonl\n"


@pytest.fixture
def make_editor(qapp, dialogs, tmp_path, monkeypatch, editor_files, boot_cmd):
    """Makes an `EditorState` of the draft of the test device (with `editor_files`), on page 9."""
    from openhasp_config_manager.gui.domain.draft.pages_data import OpenHaspDevicePagesData
    from openhasp_config_manager.gui.qtcore.operations import OperationStatus
    from openhasp_config_manager.gui.quick.shared import plate_link
    from openhasp_config_manager.gui.quick.shared.editor_state import EditorState

    monkeypatch.setattr(plate_link, "SEND_DELAY_SECONDS", 0)
    root = copy_test_config(tmp_path, {**editor_files, f"{DEVICE_DIR}/boot.cmd": boot_cmd})
    loaded = load_device(create_config_manager(root), "test_device")
    session = PlateSession(device=loaded.device)
    session.load(loaded.components, loaded.renderer)
    pages_data = OpenHaspDevicePagesData(
        device=loaded.device,
        name=loaded.cmd_component.name,
        jsonl_components=loaded.jsonl_components,
        part_includers=loaded.part_includers,
    )
    made = []

    def make(ui_session=None):
        state = EditorState(OperationStatus(), dialogs, ui_session=ui_session)
        state.set_data(session=session, pages_data=pages_data, page=9)
        made.append(state)
        return state

    yield make
    for state in made:
        state.clear()


@pytest.fixture
def editor(make_editor):
    return make_editor()

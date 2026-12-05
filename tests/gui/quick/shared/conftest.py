"""The backends of the Qt Quick window that hold shared state, without a window: an `EditorState` of the test device."""

import asyncio

import pytest

from openhasp_config_manager.gui.domain.draft.files import load_device
from openhasp_config_manager.gui.domain.draft.session import PlateSession
from openhasp_config_manager.openhasp_client.openhasp import OpenHaspClient
from tests.gui.page_layout_editor.helpers import EDITOR_JSONL, _Plate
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


@pytest.fixture
def sent(monkeypatch):
    """Records what is sent to the plates, per device."""
    from openhasp_config_manager.gui.quick.shared import plate_link
    from tests.gui.quick.support.plates import RECORDED, Plates

    plates = Plates()

    def recording(name):
        async def method(client, *args):
            plates.record(client._device.name, name, *args)

        return method

    for name in RECORDED:
        monkeypatch.setattr(OpenHaspClient, name, recording(name))
    monkeypatch.setattr(plate_link, "SEND_DELAY_SECONDS", 0)
    return plates


@pytest.fixture
def make_app(qapp, async_loop, broker, sent):
    """
    Makes the backends of the window (`App`) without a window, for a config directory: `make_app(cfg_root, **deps)`. The
    devices load at once (`at_once`), changes on disk are not watched, the dialogs are a `FakeDialogs` and the UI session
    is in memory, unless the test gives others.
    """
    from PyQt6 import sip
    from PyQt6.QtCore import QCoreApplication, QEvent

    from openhasp_config_manager.gui.qtcore.ui_session_store import UiSessionStore
    from openhasp_config_manager.gui.quick.app import App, Dependencies
    from openhasp_config_manager.gui.quick.shared.config import at_once

    made = []

    def make(cfg_root, **deps):
        deps.setdefault("dialogs", FakeDialogs())
        deps.setdefault("watch", False)
        deps.setdefault("background", at_once)
        if "settings" not in deps:
            deps.setdefault("ui_session", UiSessionStore.in_memory())
        app = App(Dependencies(create_config_manager(cfg_root), **deps))
        made.append(app)
        app.start()
        return app

    yield make
    for app in made:
        app.shutdown()
    # what was sent and what closing the connections scheduled ends, and calls back, before the backends go
    asyncio.run_coroutine_threadsafe(asyncio.sleep(0.05), async_loop).result(timeout=5)
    QCoreApplication.processEvents()
    for app in made:
        sip.delete(app)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

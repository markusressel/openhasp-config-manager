"""The Code view of the Qt Quick window: a window with the test device loaded, its page in `editor.jsonl`."""

from pathlib import Path

import pytest

from tests.helpers import DEVICE_DIR, TEST_DEVICE, copy_test_config, create_config_manager, write_page

PAGE = (
    '{"page": 1, "id": 0}\n'
    '{"page": 1, "id": 1, "obj": "btn", "x": 10, "y": 20, "w": 100, "h": 50, "text": "Hello"}\n'
    '{"page": 1, "id": 2, "obj": "label", "x": 10, "y": 80, "w": 200, "h": 30, "text": "World"}\n'
)


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    root = copy_test_config(tmp_path)
    write_page(root, PAGE)
    return root


@pytest.fixture
def page(cfg_root) -> Path:
    return cfg_root / DEVICE_DIR / "editor.jsonl"


@pytest.fixture
def make_window(async_loop, broker, sent, make_ui, cfg_root):
    def make(**deps):
        ui = make_ui(config_manager=create_config_manager(cfg_root), **deps)
        ui.app.tabs.openDevice(TEST_DEVICE)
        ui.wait_until(lambda: ui.app.tabs.editor.session is not None)
        ui.settle()
        return ui

    return make


@pytest.fixture
def dialogs():
    from tests.gui.quick.support.dialogs import FakeDialogs

    return FakeDialogs()


@pytest.fixture
def ui(make_window, dialogs):
    return make_window(dialogs=dialogs)

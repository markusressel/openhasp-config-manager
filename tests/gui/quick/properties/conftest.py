"""The Properties and Page JSONL views: the backends of a window (`make_app`) with the test device open on page 9."""

import pytest

from tests.gui.page_layout_editor.helpers import EDITOR_JSONL
from tests.gui.quick.shared.helpers import open_device
from tests.helpers import DEVICE_DIR, copy_test_config


@pytest.fixture
def editor_files():
    """:return: the files the test writes into the config directory: path -> content (classes override it)"""
    return {"devices/test_device/editor.jsonl": EDITOR_JSONL}


@pytest.fixture
def boot_cmd():
    """:return: the startup script of the device (classes override it)"""
    return "run L:/home_page.jsonl\nrun L:/editor.jsonl\n"


@pytest.fixture
def cfg(tmp_path, editor_files, boot_cmd):
    return copy_test_config(tmp_path, {**editor_files, f"{DEVICE_DIR}/boot.cmd": boot_cmd})


@pytest.fixture
def app(make_app, cfg):
    """The app with the test device open, on page 9, in Edit mode."""
    app = make_app(cfg)
    open_device(app, "test_device")
    app.tabs.editor.go_to_page(9)
    app.tabs.editor.set_edit_mode(True)
    return app


@pytest.fixture
def editor(app):
    return app.tabs.editor


@pytest.fixture
def inspector(app):
    return app.properties.inspector

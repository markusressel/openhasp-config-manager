"""The preview in Qt Quick: a window with the test device open (`ui`, `make_window`)."""

from pathlib import Path

import pytest

from tests.helpers import DEVICE_DIR, TEST_DEVICE, copy_test_config, create_config_manager

SHOWCASE_JSONL = """{"page": 2, "id": 1, "obj": "label", "x": 10, "y": 10, "w": 300, "h": 30, "text": "Showcase", "text_font": 24}
{"page": 2, "id": 2, "obj": "btn", "x": 10, "y": 50, "w": 120, "h": 50, "text": "Button"}
{"page": 2, "id": 3, "obj": "btn", "x": 140, "y": 50, "w": 120, "h": 50, "text": "Toggle", "toggle": true, "val": 1}
{"page": 2, "id": 4, "obj": "switch", "x": 280, "y": 55, "w": 80, "h": 40, "val": 1}
{"page": 2, "id": 5, "obj": "slider", "x": 10, "y": 120, "w": 250, "h": 20, "val": 40}
{"page": 2, "id": 6, "obj": "arc", "x": 280, "y": 110, "w": 120, "h": 120, "val": 60}
{"page": 2, "id": 7, "obj": "checkbox", "x": 10, "y": 160, "w": 150, "h": 30, "text": "Check", "val": 1}
{"page": 2, "id": 8, "obj": "dropdown", "x": 10, "y": 200, "w": 160, "h": 40, "options": "One\\nTwo\\nThree"}
{"page": 2, "id": 9, "obj": "bar", "x": 10, "y": 260, "w": 250, "h": 20, "val": 70}
{"page": 2, "id": 10, "obj": "led", "x": 420, "y": 60, "w": 30, "h": 30, "val": 255}
{"page": 2, "id": 11, "obj": "btn", "x": "{{ 10 * 42 }}", "y": 250, "w": 50, "h": 50, "text": "T"}
"""
"""A page with an object of the common types, and one whose `x` is a template (it can't be dragged)."""


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    """A copy of the test config whose device loads its home pages and `showcase.jsonl` (page 2)."""
    return copy_test_config(
        tmp_path,
        {
            f"{DEVICE_DIR}/showcase.jsonl": SHOWCASE_JSONL,
            f"{DEVICE_DIR}/boot.cmd": "run L:/home_page.jsonl\nrun L:/home_test_page.jsonl\nrun L:/showcase.jsonl\n",
        },
    )


@pytest.fixture
def make_window(async_loop, broker, sent, make_ui, cfg_root):
    """`make_window(mode=..., **deps)`: the window with the tab of the test device open."""

    def make(**deps):
        ui = make_ui(config_manager=create_config_manager(cfg_root), **deps)
        ui.app.tabs.openDevice(TEST_DEVICE)
        ui.wait_until(lambda: ui.app.tabs.editor.session is not None)
        ui.settle()
        return ui

    return make


@pytest.fixture
def ui(make_window):
    return make_window()

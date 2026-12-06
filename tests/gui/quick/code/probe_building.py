"""
Measures what opening a device and a code tab builds: the objects of the window and the time until it is drawn again.
Not a test (pytest doesn't collect it); from the repository root:

    QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/gui/quick/code/probe_building.py -q -s -p no:cacheprovider

Each run is a window of its own; take the median of the runs.
"""

import time

import pytest
from PyQt6 import sip
from PyQt6.QtCore import QObject
from PyQt6.QtGui import QGuiApplication

from tests.helpers import DEVICE_DIR, TEST_DEVICE, create_config_manager


def _frame(ui):
    QGuiApplication.processEvents()
    ui.window.grabWindow()


def _items(ui) -> int:
    """The items of the window and every object below them (popups and their content too, built while closed)."""
    found = set()
    for item in ui.all_items():
        found.add(sip.unwrapinstance(item))
        found.update(sip.unwrapinstance(child) for child in item.findChildren(QObject))
    return len(found)


@pytest.mark.parametrize("run", range(5))
def test_probe(async_loop, broker, sent, make_ui, cfg_root, run):
    ui = make_ui(config_manager=create_config_manager(cfg_root))
    ui.app.code.setMode("source")
    ui.settle()
    _frame(ui)
    before = _items(ui)
    start = time.perf_counter()
    ui.app.tabs.openDevice(TEST_DEVICE)
    ui.wait_until(lambda: ui.app.tabs.editor.session is not None)
    ui.settle()
    _frame(ui)
    device = (time.perf_counter() - start) * 1000
    device_items = _items(ui) - before

    before = _items(ui)
    start = time.perf_counter()
    ui.app.code.open_file(cfg_root / DEVICE_DIR / "editor.jsonl", 1)
    ui.settle()
    _frame(ui)
    code_tab = (time.perf_counter() - start) * 1000
    code_items = _items(ui) - before

    ui.app.toolWindows.open("properties_dock")
    ui.settle()
    _frame(ui)
    editor = ui.app.tabs.editor
    button = next(obj for obj in editor.page_objects if obj.get("page") == 1 and obj.get("id") == 1)
    before = _items(ui)
    start = time.perf_counter()
    editor.select([button])
    ui.settle()
    _frame(ui)
    select = (time.perf_counter() - start) * 1000
    select_items = _items(ui) - before
    print(
        f"\nopen the device: {device:.1f} ms, {device_items} objects; open a code tab: {code_tab:.1f} ms, {code_items} "
        f"objects; select a button (the properties): {select:.1f} ms, {select_items} objects"
    )

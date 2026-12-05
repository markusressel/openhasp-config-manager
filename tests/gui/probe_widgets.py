"""
The baseline of the GUI in Qt Widgets, for the move to Qt Quick (`docs/qt-quick-migration.md`): how long loading a device,
switching pages and resizing the window take, and the memory, offscreen. Not collected by pytest (no `_test` in the name);
run it on purpose, twice, and take the second numbers:

    QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/gui/probe_widgets.py -s -p no:cacheprovider

`PROBE_CONFIG=<dir> PROBE_DEVICE=<name>` measures another config directory (copied first, nothing is written into it).
"""

import os
import resource
import shutil
import statistics
import time
from pathlib import Path

import pytest

from openhasp_config_manager.gui.domain.draft.page_objects import get_navigable_page_indices
from tests.gui.helpers import create_editor_cfg_root, wait_until


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    if "PROBE_CONFIG" in os.environ:
        target = tmp_path / "config"
        shutil.copytree(os.environ["PROBE_CONFIG"], target, ignore=shutil.ignore_patterns(".openhasp-config-manager"))
        return target
    return create_editor_cfg_root(tmp_path)


def _times(action, count: int) -> tuple[float, float]:
    """The mean and the longest time of `count` runs of `action(i)`, in ms."""
    from PyQt6.QtWidgets import QApplication

    times = []
    for i in range(count):
        start = time.perf_counter()
        action(i)
        QApplication.processEvents()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.mean(times), max(times)


def test_probe(create_window):
    from PyQt6.QtWidgets import QApplication

    device = os.environ.get("PROBE_DEVICE", "test_device")
    start = time.perf_counter()
    window = create_window()
    window.resize(1600, 1000)
    window.show()
    QApplication.processEvents()
    built = time.perf_counter()
    wait_until(lambda: window.devices, timeout_ms=60000)
    window.on_device_selected(device)
    wait_until(lambda: window.session is not None and window.session.is_loaded, timeout_ms=60000)
    QApplication.processEvents()
    loaded = time.perf_counter()

    editor = window.page_layout_editor_widget
    pages = get_navigable_page_indices(editor.working_objects) or [1]
    switch = _times(lambda i: editor.set_page_index(pages[i % len(pages)]), 3 * len(pages))
    sizes = [(1600 - 20 * (i % 20), 1000 - 10 * (i % 20)) for i in range(40)]
    resize = _times(lambda i: window.resize(*sizes[i]), len(sizes))
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024

    print(
        f"\nPROBE window {1000 * (built - start):.0f} ms, device loaded {1000 * (loaded - built):.0f} ms, "
        f"{len(pages)} pages, page switch mean {switch[0]:.1f} ms max {switch[1]:.1f} ms, "
        f"resize mean {resize[0]:.1f} ms max {resize[1]:.1f} ms, max RSS {rss:.0f} MB"
    )

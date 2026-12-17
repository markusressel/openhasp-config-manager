"""
The preview in Qt Quick against the baseline of the earlier window ("Baseline" in `docs/development/qt-quick-migration.md`):
how long switching pages and resizing the window take, offscreen, with the same config and window sizes. Not collected by
pytest (no `_test` in the name); run it on purpose, twice, and take the second numbers:

    QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/gui/quick/preview/probe_preview.py -s -p no:cacheprovider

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
from tests.gui.helpers import create_editor_cfg_root
from tests.helpers import create_config_manager


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    if "PROBE_CONFIG" in os.environ:
        target = tmp_path / "config"
        shutil.copytree(os.environ["PROBE_CONFIG"], target, ignore=shutil.ignore_patterns(".openhasp-config-manager"))
        return target
    return create_editor_cfg_root(tmp_path)


def _times(action, count: int) -> tuple[float, float]:
    """The mean and the longest time of `count` runs of `action(i)` (and the frame it causes), in ms."""
    from PyQt6.QtGui import QGuiApplication

    times = []
    for i in range(count):
        start = time.perf_counter()
        action(i)
        QGuiApplication.processEvents()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.mean(times), max(times)


def test_probe(async_loop, broker, sent, make_ui, cfg_root):
    device = os.environ.get("PROBE_DEVICE", "test_device")
    start = time.perf_counter()
    ui = make_ui(config_manager=create_config_manager(cfg_root))
    ui.window.resize(1600, 1000)
    ui.settle()
    built = time.perf_counter()
    ui.app.tabs.openDevice(device)
    ui.wait_until(lambda: ui.app.tabs.editor.session is not None, timeout=60000)
    ui.settle()
    loaded = time.perf_counter()

    editor = ui.app.tabs.editor
    pages = get_navigable_page_indices(editor.session.working_objects) or [1]
    switch = _times(lambda i: editor.goToPage(pages[i % len(pages)]), 3 * len(pages))
    sizes = [(1600 - 20 * (i % 20), 1000 - 10 * (i % 20)) for i in range(40)]
    resize = _times(lambda i: ui.window.resize(*sizes[i]), len(sizes))
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024

    print(
        f"\nPROBE quick window {1000 * (built - start):.0f} ms, device loaded {1000 * (loaded - built):.0f} ms, "
        f"{len(pages)} pages, page switch mean {switch[0]:.1f} ms max {switch[1]:.1f} ms, "
        f"resize mean {resize[0]:.1f} ms max {resize[1]:.1f} ms, max RSS {rss:.0f} MB"
    )

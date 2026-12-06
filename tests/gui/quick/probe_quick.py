"""
The whole window in Qt Quick against the baseline of the widgets (`tests/gui/probe_widgets.py`, `docs/qt-quick-migration.md`):
the window built, a device loaded, switching pages, resizing the window and the memory, offscreen, with the views the
window opens at first (Devices, Files, Code); and the start of both windows, from the start of the process to their first
frame, warm. Not collected by pytest (no `_test` in the name); run it on purpose, twice, and take the second numbers:

    QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/gui/quick/probe_quick.py -s -p no:cacheprovider

`PROBE_CONFIG=<dir> PROBE_DEVICE=<name>` measures another config directory (copied first, nothing is written into it).
`-k start` measures only the start (`PROBE_STARTS`, default 5, the median of them).
"""

import os
import re
import resource
import shutil
import signal
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from openhasp_config_manager.gui.domain.draft.page_objects import get_navigable_page_indices
from tests.gui.helpers import create_editor_cfg_root
from tests.helpers import create_config_manager

SHOWED = re.compile(r"The window showed after ([0-9.]+) s")
"""What `gui.splash` logs at the first frame of a window."""
START_TIMEOUT = 60
"""Seconds a start may take before the probe gives up on it."""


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


def _start(cfg_root: Path, home: Path, gui: str) -> float:
    """:return: seconds from the start of the process to the first frame of the window (`gui.splash` logs it)"""
    env = {
        **os.environ,
        "QT_QPA_PLATFORM": "offscreen",
        "XDG_CONFIG_HOME": str(home),
        "OHCM_GUI": gui,
        "PYTHONPATH": str(Path(__file__).parents[3]),
    }
    # the tests turn the cache of the compiled QML off; the app keeps it (warm: from the start before)
    env.pop("QML_DISABLE_DISK_CACHE", None)
    main = "import sys; from openhasp_config_manager.launcher import main; sys.argv[0] = 'openhasp-config-manager'; main()"
    process = subprocess.Popen(
        [sys.executable, "-c", main, "gui", "-c", str(cfg_root)],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    assert process.stdout is not None
    # a window that never shows (or doesn't quit) would keep the loop reading forever
    stopper = threading.Timer(START_TIMEOUT, process.kill)
    stopper.start()
    try:
        for line in process.stdout:
            found = SHOWED.search(line)
            if found:
                process.send_signal(signal.SIGTERM)
                process.communicate(timeout=30)
                return float(found.group(1))
        process.wait()
    finally:
        stopper.cancel()
    raise AssertionError(f"the {gui} window did not show within {START_TIMEOUT} s")


def test_start(cfg_root, tmp_path):
    """Both windows, warm (each started once first), the median of `PROBE_STARTS` starts."""
    count = int(os.environ.get("PROBE_STARTS", "5"))
    home = tmp_path / "home"
    results = {}
    for gui in ("widgets", "quick"):
        _start(cfg_root, home, gui)
        results[gui] = statistics.median(_start(cfg_root, home, gui) for _ in range(count))
    print(f"\nPROBE start, warm: widgets {results['widgets']:.2f} s, quick {results['quick']:.2f} s")

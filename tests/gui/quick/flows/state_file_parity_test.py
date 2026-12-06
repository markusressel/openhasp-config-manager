"""
The state file of the window in Qt Quick is the widget window's: both windows run on copies of the same config with the
same steps, and write the same `gui-state.json`, `preview.png` and `preview/<device>/current.png`, apart from the pid,
the times and the config directory. Until Phase 4 deletes the widget window.
"""

import json
import shutil
from pathlib import Path

from PyQt6.QtGui import QImage

from tests.gui.helpers import wait_until
from tests.gui.quick.flows.conftest import SHOTS
from tests.gui.quick.shared.part_tabs_test import OTHER_DEVICE
from tests.helpers import DEVICE_DIR, TEST_DEVICE, create_config_manager

STATE = ".openhasp-config-manager"
VOLATILE = {"pid", "time", "written", "loaded", "updated", "started"}


def _normalized(value, config_dir: str):
    """The state without what differs between two runs: the pid, the times, the config directory."""
    if isinstance(value, dict):
        return {key: _normalized(item, config_dir) for key, item in value.items() if key not in VOLATILE}
    if isinstance(value, list):
        return [_normalized(item, config_dir) for item in value]
    if isinstance(value, str):
        return value.replace(config_dir, "<config>")
    return value


def _state(root: Path) -> dict:
    return json.loads((root / STATE / "gui-state.json").read_text())


def _images(root: Path) -> dict:
    folder = root / STATE
    return {str(path.relative_to(folder)): QImage(str(path)) for path in sorted(folder.rglob("*.png"))}


def _object(objects, obj_id: int):
    return next(obj for obj in objects if obj.get("id") == obj_id)


def test_both_windows_write_the_same_state_file(async_loop, broker, make_ui, create_window, cfg_root, tmp_path):
    from openhasp_config_manager.gui.qt.widgets.source.code_view import CodeViewMode

    # the widget window on `cfg_root` (its fixture), the quick one on a copy of the same files
    quick_root = tmp_path / "quick" / "cfg"
    shutil.copytree(cfg_root, quick_root)
    page = Path(DEVICE_DIR) / "page.jsonl"

    # --- the widget window ---
    window = create_window()
    window.resize(1600, 1000)
    window.show()
    wait_until(lambda: window.devices)
    window.on_device_selected(OTHER_DEVICE)
    wait_until(lambda: window.session is not None and window.session.is_loaded)
    window.on_device_selected(TEST_DEVICE)
    wait_until(lambda: window.session is not None and window.session.is_loaded and window.session.device.name == TEST_DEVICE)
    editor = window.page_layout_editor_widget
    editor.set_edit_mode(True)
    window.code_view.set_mode(CodeViewMode.SPLIT)
    window.source_editor.open_file((cfg_root / page).resolve())
    title = _object(editor.page_objects, 1)
    editor.page_preview_widget.select_object(title)
    window.session.set_source_value(title, "x", 30)
    editor.page_preview_widget.select_object(_object(editor.page_objects, 1))

    # --- the quick window ---
    ui = make_ui(config_manager=create_config_manager(quick_root), state_file=True)
    ui.window.resize(1600, 1000)
    app = ui.app
    app.tabs.openDevice(OTHER_DEVICE)
    ui.wait_until(lambda: app.tabs.editor.session is not None)
    app.tabs.openDevice(TEST_DEVICE)
    ui.wait_until(lambda: app.tabs.activeId == f"dev:{TEST_DEVICE}" and app.tabs.editor.session is not None)
    quick = app.tabs.editor
    quick.set_edit_mode(True)
    app.toolWindows.open("jsonl_dock")
    app.code.setMode("split")
    app.code.open_file((quick_root / page).resolve(), 1)
    quick.select([_object(quick.page_objects, 1)])
    quick.session.set_source_value(_object(quick.page_objects, 1), "x", 30)
    quick.select([_object(quick.page_objects, 1)])
    ui.settle()

    # THEN: once both wrote what they show
    def written(root: Path) -> bool:
        state = _state(root) if (root / STATE / "gui-state.json").exists() else {}
        device = state.get("device") or {}
        return bool(device.get("draft", {}).get("modified")) and bool(device.get("selection"))

    ui.wait_until(lambda: written(cfg_root) and written(quick_root), timeout=5000)
    ui.wait_until(lambda: set(_images(cfg_root)) == set(_images(quick_root)), timeout=5000)
    widget_state = _normalized(_state(cfg_root), str(cfg_root.resolve()))
    quick_state = _normalized(_state(quick_root), str(quick_root.resolve()))
    assert quick_state == widget_state

    widget_images, quick_images = _images(cfg_root), _images(quick_root)
    assert set(quick_images) == {"preview.png", f"preview/{TEST_DEVICE}/current.png", f"preview/{OTHER_DEVICE}/current.png"}
    for name, image in widget_images.items():
        other = quick_images[name]
        if SHOTS:
            image.save(str(Path(SHOTS) / f"parity_widget_{name.replace('/', '_')}"))
            other.save(str(Path(SHOTS) / f"parity_quick_{name.replace('/', '_')}"))
        assert other.size() == image.size(), name
        # the same pixels, but where the frame of the selection crosses an object: the preview in Qt Quick draws it over
        # the object, the widget one under its text (2 pixels of "Title" here)
        assert _differing(image, other) <= 4, name


def _differing(image: QImage, other: QImage) -> int:
    """:return: how many pixels of two images of the same size differ"""
    a = image.convertToFormat(QImage.Format.Format_RGB32)
    b = other.convertToFormat(QImage.Format.Format_RGB32)
    return sum(a.pixel(x, y) != b.pixel(x, y) for y in range(a.height()) for x in range(a.width()))

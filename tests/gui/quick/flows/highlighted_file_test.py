"""
Flows of the whole window: removing an object while its file is highlighted in the Files tree (the preview dims the
objects of the other files). The widget window checks the same in `page_layout_editor/files_test.py`.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from openhasp_config_manager.gui.quick.window.dialogs import YES
from tests.gui.quick.preview.helpers import middle, plate_point
from tests.helpers import DEVICE_DIR


def test_removing_an_object_while_its_file_is_highlighted_rebuilds_the_properties_once(ui, cfg_root, monkeypatch):
    editor = ui.app.tabs.editor
    inspector = ui.app.properties.inspector
    ui.app.commands.trigger("edit_mode")
    ui.settle()

    # GIVEN: page.jsonl selected in the Files tree: its objects are highlighted, the others dimmed
    ui.click("fileRow_page.jsonl")
    page = str((cfg_root / DEVICE_DIR / "page.jsonl").resolve())
    assert editor.highlighted_component == page
    title = next(obj for obj in editor.page_objects if obj.get("id") == 1)
    at = plate_point(ui, *middle({**title, "w": 40, "h": 20}))
    QTest.mouseClick(ui.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
    ui.settle()
    assert [obj.get("id") for obj in editor.selected] == [1]
    assert editor.highlighted_component == page
    shown = []
    original = inspector._show
    monkeypatch.setattr(inspector, "_show", lambda: shown.append(1) or original())

    # WHEN: Delete, and yes
    ui.app.asker.answers = [YES]
    ui.key(Qt.Key.Key_Delete)

    # THEN: only the title is gone, the properties are built again once and show nothing
    assert ui.app.asker.titles == ["Remove object"]
    assert sorted(obj.get("id") for obj in editor.page_objects) == [20, 21, 30, 31]
    assert editor.selected == []
    assert len(shown) == 1
    assert inspector.view["kind"] == "none"
    assert ui.shows("properties_hint")

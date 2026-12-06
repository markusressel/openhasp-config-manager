"""
Flows of the whole window around parts and the text: a part tab opened from the Files tree is saved and stays in part
mode, a part that no page includes is shown on its own from the context menu of its text (with vars of its own, saved
alone, Done asking about its changes), and a page file is no part. The ports of `TestPartMode` and `TestPartAlone` of
`tests/gui/source_editor_window_test.py`.
"""

from PyQt6.QtCore import QObject, QPointF, Qt

from openhasp_config_manager.gui.quick.window.dialogs import CANCEL, DISCARD, SAVE
from tests.gui.helpers import gui_state
from tests.gui.quick.shared.part_tabs_test import PAGE_JSONL, TILE_JSONL
from tests.helpers import DEVICE_DIR, TEST_DEVICE

RIGHT = Qt.MouseButton.RightButton

# a part with templates that no page includes: its vars come from the Instance group of the properties
CARD_JSONL = '{"page": "{{ card.page }}", "id": "{{ card.id }}", "obj": "label", "x": 5, "text": "{{ title }}"}\n'


def _part_object(editor, obj_id: int):
    return next(obj for obj in editor.page_objects if obj.get("id") == obj_id)


def _state(cfg_root) -> dict:
    return gui_state(cfg_root).get("device") or {}


def test_the_files_tree_opens_a_part_tab_and_saving_writes_the_part(make_window, cfg_root):
    ui = make_window(state_file=True)
    tile = cfg_root / "common" / "parts" / "tile.jsonl"
    page = cfg_root / DEVICE_DIR / "page.jsonl"
    pages = ui.app.tabs.editor

    # WHEN: "Edit the part" in the Files tree, and the text of the instance typed into the properties
    ui.click("fileRow_tile.jsonl", RIGHT)
    ui.click("fileMenu_edit_part")
    editor = ui.app.tabs.editor
    instance = editor.part_mode
    if not editor.edit_mode:
        ui.app.commands.trigger("edit_mode")
    editor.select([_part_object(editor, 20)])
    ui.click("template_text")
    ui.key(Qt.Key.Key_Home)
    ui.type("#")
    ui.key(Qt.Key.Key_Return)

    # THEN: in a tab of its own, in the draft of the pages; the state file says so
    assert editor is not pages and editor.session is pages.session
    ui.wait_until(lambda: (_state(cfg_root).get("part_mode") or {}).get("part") == "common/parts/tile.jsonl", 5000)
    state = _state(cfg_root)
    assert state["new_objects_file"] == "common/parts/tile.jsonl"
    ui.wait_until(lambda: (_state(cfg_root).get("draft") or {}).get("files"), 5000)
    assert _state(cfg_root)["draft"]["files"] == [
        {"file": "common/parts/tile.jsonl", "changed": ["p1b{{ id }}"], "added": [], "deleted": []}
    ]

    # WHEN: saved (a shared part: it asks)
    ui.app.asker.answer = SAVE
    ui.click("fileButton_save")

    # THEN: only the part is written, and the tab goes on in part mode
    assert tile.read_text() == TILE_JSONL.replace('"text": "{{ id }}"', '"text": "#{{ id }}"')
    assert page.read_text() == PAGE_JSONL
    assert not editor.dirty
    assert ui.app.tabs.editor is editor and editor.part_mode == instance
    assert ui.shows("partModeBar")


def _edit_the_part_from_the_text(ui, path):
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("split")
    ui.app.code.open_file(path.resolve(), 1)
    ui.settle()
    ui.click("textEdit", RIGHT, at=QPointF(20, 5))
    menu = next(
        found
        for item in ui.all_items()
        if (found := item.findChild(QObject, "editorMenu", Qt.FindChildOption.FindDirectChildrenOnly)) is not None
    )
    ui.wait_until(lambda: menu.property("opened"))
    ui.click("editPartItem")


def test_the_text_editor_shows_a_part_on_its_own_and_saving_writes_only_the_part(make_window, cfg_root):
    # GIVEN: written before the window loads the device
    card = cfg_root / DEVICE_DIR / "card.jsonl"
    card.write_text(CARD_JSONL)
    ui = make_window(state_file=True)
    tabs = ui.app.tabs
    pages = tabs.active
    device_session = tabs.session

    # WHEN
    _edit_the_part_from_the_text(ui, card)

    # THEN: a part tab without a page of the device, with a placeholder for each variable
    tab = tabs.active
    editor = tabs.editor
    alone = tabs.session
    assert tab is not pages and tab.alone
    assert alone is not device_session and editor.session is alone
    assert [obj.get("id") for obj in editor.page_objects] == [1]
    assert editor.partBar["alone"] and "No page of test_device includes it" in editor.partBar["hint"]
    assert ui.shows("partModeBar") and ui.shows("partModeBar_info")
    ui.wait_until(lambda: (_state(cfg_root).get("part_mode") or {}).get("alone"), 5000)
    assert _state(cfg_root)["files"] == []

    # WHEN: vars of its own, and a change of the part
    [label] = editor.page_objects
    alone.set_directive_value(label, "vars", {"card": {"page": 9, "id": 7}, "title": "Hello"})
    editor.editing.set_source_value(label, "x", 6)

    # THEN: rendered with them; Save writes only the part
    assert (label["page"], label["id"], label["text"]) == (9, 7, "Hello")
    assert ui.app.commands.enabledMap["save"]
    ui.click("fileButton_save")
    assert card.read_text() == CARD_JSONL.replace('"x": 5', '"x": 6')
    assert not alone.is_dirty and tabs.session is alone

    # WHEN: another change, then Done, cancelled
    editor.editing.set_source_value(label, "x", 7)
    ui.app.asker.answer = CANCEL
    ui.click("partModeBar_done")

    # THEN: it stays, with its change
    assert tabs.active is tab
    assert "card.jsonl (part)" in ui.app.drafts.dirty_names(tabs.tabs)

    # WHEN: Done, discarding
    ui.app.asker.answer = DISCARD
    ui.click("partModeBar_done")

    # THEN: the tab is closed, back on the pages of the device; the file has what was saved
    assert tab not in tabs.tabs
    assert tabs.active is pages and tabs.session is device_session
    assert card.read_text() == CARD_JSONL.replace('"x": 5', '"x": 6')


def test_a_page_file_is_not_shown_as_a_part(ui, cfg_root):
    failures = []
    ui.app.status.failed.connect(lambda *args: failures.append(args))
    page = cfg_root / DEVICE_DIR / "page.jsonl"

    # WHEN: "Edit the part" in the context menu of the text of a page file
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.open_file(page.resolve(), 1)
    ui.app.code.editPart()

    # THEN
    assert [tab.id for tab in ui.app.tabs.tabs] == [f"dev:{TEST_DEVICE}"]
    assert failures == [("Editing the part page.jsonl", "it is a page file of the device: edit its objects on the page")]

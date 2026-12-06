"""
Flows of the whole window: changes on disk (an editor or an LLM writes the config directory while the window runs), and
the file operations of the Files tree. The widget window checks the same in `disk_changes_test.py` and
`file_actions_test.py`.
"""

from PyQt6.QtCore import Qt

from tests.gui.quick.flows.conftest import shot
from tests.helpers import DEVICE_DIR

PAGE = '{"page": 1, "id": 1, "obj": "label", "x": 10, "y": 10, "text": "From disk"}\n'


def _title(editor):
    return next(obj for obj in editor.page_objects if obj.get("id") == 1)


def _write(ui, path, text):
    """Writes a file as another program does, and tells the window as its watcher would."""
    path.write_text(text)
    ui.app.config.changedOnDisk.emit({path.resolve()})
    ui.settle()


def _type_title(ui, text: str):
    editor = ui.app.tabs.editor
    if not editor.edit_mode:
        ui.app.commands.trigger("edit_mode")
    editor.select([_title(editor)])
    ui.click("field_text")
    ui.key(Qt.Key.Key_End)
    ui.type(text)


def test_a_clean_draft_reloads_quietly_on_the_same_page(ui, cfg_root):
    editor = ui.app.tabs.editor
    editor.goToPage(2)
    page = cfg_root / DEVICE_DIR / "page.jsonl"
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("split")
    ui.app.code.open_file(page.resolve(), 1)

    # WHEN
    _write(ui, page, PAGE)

    # THEN: the draft, the open text and the page shown
    editor = ui.app.tabs.editor
    ui.wait_until(
        lambda: any(obj.get("text") == "From disk" for objs in editor.session.working_objects.values() for obj in objs)
    )
    assert editor.page == 2
    assert not ui.shows("diskChangesBanner")
    assert ui.app.code.buffer_of(page.resolve()).text == PAGE


def test_a_dirty_draft_shows_the_banner_and_reload_takes_the_files(ui, cfg_root):
    _type_title(ui, "X")
    page = cfg_root / DEVICE_DIR / "page.jsonl"

    # WHEN
    _write(ui, page, PAGE)

    # THEN: the draft stays, the banner asks
    ui.wait_until(lambda: ui.shows("diskChangesBanner"))
    assert _title(ui.app.tabs.editor)["text"] == "TitleX"
    ui.grab(shot("disk_changes_banner"))

    # WHEN: Reload from disk
    ui.click("diskChanges_reload")

    # THEN
    editor = ui.app.tabs.editor
    assert _title(editor)["text"] == "From disk" and not editor.dirty
    ui.wait_until(lambda: not ui.shows("diskChangesBanner"))


def test_a_dirty_draft_keeps_its_changes_when_asked(ui, cfg_root):
    _type_title(ui, "X")

    _write(ui, cfg_root / DEVICE_DIR / "page.jsonl", PAGE)
    ui.wait_until(lambda: ui.shows("diskChangesBanner"))
    ui.click("diskChanges_keep")

    editor = ui.app.tabs.editor
    assert _title(editor)["text"] == "TitleX" and editor.dirty
    ui.wait_until(lambda: not ui.shows("diskChangesBanner"))


def test_a_rename_in_files_changes_the_references_the_code_and_the_draft(ui, cfg_root):
    part = cfg_root / "common" / "parts" / "tile.jsonl"
    page = cfg_root / DEVICE_DIR / "page.jsonl"
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("split")
    ui.app.code.open_file(part.resolve(), 1)
    ui.app.code.open_file(page.resolve(), 1)
    ui.app.asker.texts = ["card.jsonl"]
    ui.app.asker.answer = "confirm"

    # WHEN: F2 on the part in the Files tree
    ui.click("fileRow_tile.jsonl")
    ui.key(Qt.Key.Key_F2)

    # THEN: the file is renamed, the !include follows, the text tabs show the new name and text
    renamed = (cfg_root / "common" / "parts" / "card.jsonl").resolve()
    ui.wait_until(lambda: renamed.exists(), timeout=5000)
    assert not part.exists()
    assert "common/parts/card.jsonl" in page.read_text()
    open_files = ui.app.code.open_files()
    assert renamed in open_files and part.resolve() not in open_files
    ui.wait_until(lambda: "card.jsonl" in ui.app.code.buffer_of(page.resolve()).text)
    # the draft loads the files again: the instances come from the renamed part
    editor = ui.app.tabs.editor
    ui.wait_until(
        lambda: any(
            editor.session.origin_of(obj) is not None and editor.session.origin_of(obj).file.name == "card.jsonl"
            for obj in editor.page_objects
        )
    )
    assert ui.shows("fileRow_card.jsonl")


def test_a_part_on_its_own_follows_a_change_on_disk(ui, cfg_root):
    card = cfg_root / DEVICE_DIR / "card.jsonl"
    ui.click("toolAction_files.show_all")
    ui.click("fileRow_card.jsonl", Qt.MouseButton.RightButton)
    ui.click("fileMenu_edit_part")
    tab = ui.app.tabs.activeId

    # WHEN
    _write(ui, card, card.read_text().replace('"x": 5', '"x": 50'))

    # THEN: the new position, still on its own in its tab
    editor = ui.app.tabs.editor
    ui.wait_until(lambda: [obj.get("x") for obj in editor.page_objects] == [50])
    assert ui.app.tabs.activeId == tab
    assert editor.partBar["alone"] and ui.shows("partModeBar")


def test_a_change_on_disk_after_saving_starts_a_new_history(ui, cfg_root):
    page = cfg_root / DEVICE_DIR / "page.jsonl"
    _type_title(ui, "X")
    ui.click("fileButton_save")
    assert ui.app.tabs.editor.undoAction["enabled"]

    # WHEN
    _write(ui, page, PAGE)

    # THEN: the files of disk, and nothing to undo
    editor = ui.app.tabs.editor
    ui.wait_until(lambda: _title(editor)["text"] == "From disk")
    assert not editor.undoAction["enabled"]
    assert not editor.dirty

"""
Flows of the whole window: Save, Revert and Deploy from the buttons below the Files tree and the menus, what the state file
says afterwards, and the problems of a failed deployment, which open the code at their line. The widget window checks
the same in `main_window_test.py`, `deploy_problems_test.py` and `source_editor_window_test.py`.
"""

import pytest
from PyQt6.QtCore import QPointF, Qt

from openhasp_config_manager.gui.quick.window import draft_actions
from openhasp_config_manager.gui.quick.window.dialogs import DISCARD
from tests.gui.helpers import gui_state
from tests.gui.quick.flows.conftest import shot
from tests.helpers import DEVICE_DIR, TEST_DEVICE

CTRL = Qt.KeyboardModifier.ControlModifier


def _title(editor):
    return next(obj for obj in editor.page_objects if obj.get("id") == 1)


def _type_title(ui, text: str):
    editor = ui.app.tabs.editor
    if not editor.edit_mode:
        ui.app.commands.trigger("edit_mode")
    editor.select([_title(editor)])
    ui.click("field_text")
    ui.key(Qt.Key.Key_End)
    ui.type(text)


@pytest.fixture
def uploads(monkeypatch):
    """No upload reaches a plate: the deployments, whether each purged."""
    deployed = []

    async def deploy_device(config_manager, device, purge=False, show_diff=False, restart=False):
        deployed.append(purge)
        return True

    monkeypatch.setattr(draft_actions, "deploy_device", deploy_device)
    return deployed


def test_save_writes_the_file_and_every_part_and_the_state_file_follow(make_window, cfg_root):
    ui = make_window(state_file=True)
    page = cfg_root / DEVICE_DIR / "page.jsonl"
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("split")
    ui.app.code.open_file(page.resolve(), 1)
    _type_title(ui, "X")
    ui.wait_until(lambda: gui_state(cfg_root).get("device", {}).get("draft", {}).get("modified") is True)
    assert gui_state(cfg_root)["device"]["draft"]["files"][0]["changed"] == ["p1b1"]

    # WHEN: the button below the Files tree
    ui.click("fileButton_save")

    # THEN: the file, the open text of it, the marks and the state file
    assert '"TitleX"' in page.read_text()
    assert ui.app.code.buffer_of(page.resolve()).text == page.read_text()
    assert not ui.app.tabs.editor.dirty and not ui.shows("status_dirty")
    ui.wait_until(lambda: gui_state(cfg_root)["device"]["draft"] == {"modified": False, "files": []})
    assert ui.app.asker.asked == []
    # the own write is no change on disk
    assert not ui.app.tabs.diskChanges.shown

    # WHEN: undo after the save: the draft has changes again, the file stays
    ui.focus("plateCanvas")
    ui.key(Qt.Key.Key_Z, CTRL)
    assert _title(ui.app.tabs.editor)["text"] == "Title" and ui.app.tabs.editor.dirty
    assert '"TitleX"' in page.read_text()


def test_revert_asks_and_loads_the_files_again(ui, cfg_root):
    _type_title(ui, "X")
    assert ui.app.tabs.editor.dirty

    # WHEN: Revert, cancelled
    ui.click("fileButton_revert")
    # THEN
    assert ui.app.asker.titles == ["Revert"] and _title(ui.app.tabs.editor)["text"] == "TitleX"

    # WHEN: Revert, confirmed
    ui.app.asker.answers = [DISCARD]
    ui.click("fileButton_revert")
    # THEN: the draft of the files, without undo of the edit
    editor = ui.app.tabs.editor
    assert _title(editor)["text"] == "Title" and not editor.dirty
    assert not editor.undoAction["enabled"]


def test_deploy_saves_first_when_asked(ui, uploads, cfg_root):
    _type_title(ui, "X")

    # WHEN: Deploy from its button, choosing to save first
    ui.app.asker.answers = [draft_actions.SAVE_AND_DEPLOY]
    ui.click("fileButton_deploy")
    ui.wait_until(lambda: uploads == [False])

    # THEN
    assert '"TitleX"' in (cfg_root / DEVICE_DIR / "page.jsonl").read_text()
    ui.wait_until(lambda: not ui.app.tabs.editor.isBusy)
    assert ui.app.statusBar.operation["role"] == "success", ui.app.statusBar.operation


def test_the_problems_of_a_deployment_show_in_devices_and_open_the_code_at_their_line(ui, monkeypatch, cfg_root):
    uploaded = []
    monkeypatch.setattr(
        "openhasp_config_manager.deployment.ConfigUploader.upload_changes", lambda *args, **kwargs: uploaded.append(args)
    )
    variables = cfg_root / DEVICE_DIR / "vars.yaml"
    variables.write_text('page_index: "{{ pages.room.index }}"\n')
    ui.app.toolWindows.close("devices_dock")
    ui.app.toolWindows.close("jsonl_dock")

    # WHEN: deployed from the Plate menu
    ui.app.commands.trigger("deploy")

    # THEN: nothing is uploaded, the Devices view shows the problems
    ui.wait_until(lambda: ui.shows("deployProblems"), timeout=5000)
    assert uploaded == []
    assert ui.app.toolWindows.isOpen("devices_dock")
    assert ui.text("deployProblemsTitle") == f"Can't deploy {TEST_DEVICE}"
    ui.grab(shot("deploy_problems"))
    # the error of the status bar, of two lines, stays in one line left of the page, the device and the connection
    operation, page = ui.item("status_operation"), ui.item("status_page")
    assert "\n" in ui.app.statusBar.operation["details"] and "\n" not in ui.app.statusBar.operation["text"]
    right = operation.mapToScene(QPointF(operation.width(), 0)).x()
    assert right <= page.mapToScene(QPointF(0, 0)).x()
    assert operation.height() <= ui.item("statusBar").height()

    # WHEN: its location is clicked
    ui.click("deployProblemLocation_0")

    # THEN: the Code view opens the file at the line
    assert ui.app.toolWindows.isOpen("jsonl_dock")
    assert ui.app.code.current_file == variables.resolve()
    assert ui.app.code.current_editor.cursor_line_column[0] == 1
    assert ui.app.code.mode != "rendered"
    ui.grab(shot("deploy_problem_opened"))

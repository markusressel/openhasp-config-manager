"""
Save, Revert and Deploy of the window in Qt Quick (`window/draft_actions.py`), without a window. Ported from
`tests/gui/deploy_purge_test.py`, the Save tests of `tests/gui/part_tabs_test.py` and `tests/gui/disk_changes_test.py`.
"""

from pathlib import Path

import pytest

from openhasp_config_manager.check import Issue, Severity
from openhasp_config_manager.deployment import OutputGenerationError
from openhasp_config_manager.gui.quick.window import draft_actions
from openhasp_config_manager.gui.quick.window.dialogs import CANCEL, DISCARD, SAVE
from tests import TestBase
from tests.gui.helpers import wait_until
from tests.gui.quick.shared.helpers import find_object, open_device
from tests.gui.quick.shared.part_tabs_test import OTHER_DEVICE, OTHER_JSONL, two_devices
from tests.helpers import DEVICE_DIR, TEST_DEVICE


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    return two_devices(tmp_path)


@pytest.fixture
def tile(cfg_root) -> Path:
    return (cfg_root / "common" / "parts" / "tile.jsonl").resolve()


@pytest.fixture
def app(make_app, cfg_root):
    app = make_app(cfg_root)
    open_device(app, TEST_DEVICE)
    return app


@pytest.fixture
def plate(monkeypatch):
    """The files on the plate, and the deployments (whether each purged), without a plate"""
    state = {"files": [], "deployments": [], "fail": None}

    async def obsolete_files(config_manager, device):
        return list(state["files"])

    async def deploy_device(config_manager, device, purge=False, show_diff=False, restart=False):
        if state["fail"] is not None:
            raise state["fail"]
        state["deployments"].append(purge)
        return True

    monkeypatch.setattr(draft_actions, "obsolete_files", obsolete_files)
    monkeypatch.setattr(draft_actions, "deploy_device", deploy_device)
    return state


def _idle(app):
    wait_until(lambda: not app.tabs.editor.busy.busy)


class TestSave(TestBase):
    def test_save_writes_the_changes_of_every_tab_after_listing_the_files_the_tab_doesnt_show(self, app, cfg_root):
        # GIVEN: a change in the tab of the test device, then the tab of another device is active
        dialogs, commands = app.asker, app.commands
        pages = app.tabs.active
        app.tabs.session.set_source_value(find_object(app.tabs.session, 5), "x", 11)
        open_device(app, OTHER_DEVICE)
        other_file = cfg_root / DEVICE_DIR / "other.jsonl"
        assert not app.tabs.session.is_dirty and commands.enabledMap["save"]

        # WHEN: the user cancels
        dialogs.answer = CANCEL
        assert not app.draftActions.save()

        # THEN
        assert dialogs.asked == [
            (
                "Save all changed files",
                f"These files have changes too, which this tab doesn't show:\n\n{DEVICE_DIR}/other.jsonl\n\nSave them anyway?",
            )
        ]
        assert other_file.read_text() == OTHER_JSONL and pages.dirty

        # WHEN: through the File menu
        dialogs.answer = SAVE
        commands.trigger("save")

        # THEN: saved, and the tab of the test device has no changes anymore
        assert '"x": 11' in other_file.read_text()
        assert not pages.dirty and app.tabs.title(pages) == TEST_DEVICE
        assert not commands.enabledMap["save"]

    def test_save_in_a_part_tab_writes_the_other_files_of_the_device_too(self, app, tile, cfg_root):
        # GIVEN: a change of the part in its tab, and one of another file of the device
        dialogs = app.asker
        dialogs.answer = SAVE
        session = app.tabs.session
        session.set_source_value(find_object(session, 5), "x", 11)
        app.tabs.edit_part(tile)
        app.tabs.editor.editing.set_source_value(find_object(session, 20), "y", 130)

        # WHEN
        assert app.draftActions.save()

        # THEN: one question about both: the file the part tab doesn't show, and the shared part
        [(_title, text)] = dialogs.asked
        assert text.startswith(f"These files have changes too, which this tab doesn't show:\n\n{DEVICE_DIR}/other.jsonl\n\n")
        assert "shared with other devices:\n\ncommon/parts/tile.jsonl\n\nThe change also affects: other_device." in text
        assert '"x": 11' in (cfg_root / DEVICE_DIR / "other.jsonl").read_text()
        assert '"y": 130' in tile.read_text()
        assert not session.is_dirty and app.drafts.config_draft.dirty_paths == []

    def test_a_part_on_its_own_is_saved_by_its_tab_alone_also_when_it_is_closed_in_the_background(self, app, cfg_root):
        # GIVEN: a change of a part on its own, and one of the pages of the device, whose tab is active
        dialogs = app.asker
        dialogs.answer = SAVE
        tabs = app.tabs
        pages = tabs.active
        card = (cfg_root / DEVICE_DIR / "card.jsonl").resolve()
        tabs.edit_part(card)
        tab = tabs.active
        tab.editor.editing.set_source_value(find_object(tab.focus.session, 7), "x", 15)
        tabs.activate_tab(pages)
        tabs.session.set_source_value(find_object(tabs.session, 5), "x", 11)

        # WHEN: its tab is closed, and the user saves the part
        assert tabs.close_tab(tab)

        # THEN: only the part is written, the pages keep their changes in their draft
        assert dialogs.titles == ["Unsaved part"] and "card.jsonl" in dialogs.asked[0][1]
        assert '"x": 15' in card.read_text()
        assert (cfg_root / DEVICE_DIR / "other.jsonl").read_text() == OTHER_JSONL and pages.dirty

    def test_saved_edits_can_be_undone_and_the_files_are_no_change_on_disk(self, app, cfg_root):
        # GIVEN
        editor = app.tabs.editor
        session = app.tabs.session
        written = []
        app.config.written.connect(written.append)
        session.set_source_value(find_object(session, 1), "x", 20)

        # WHEN: (a change of the page file only: nothing to ask)
        assert app.draftActions.save()

        # THEN: the draft is kept (not loaded again) and has no changes; the files are the app's own writes
        assert app.asker.asked == []
        assert app.tabs.session is session and not session.is_dirty
        assert written == [{(cfg_root / DEVICE_DIR / "page.jsonl").resolve()}]
        assert app.config.own_writes.foreign(written[0]) == set()
        assert editor.undoAction["text"] == "Undo Change x of p1b1"
        editor.undo()
        assert find_object(session, 1)["x"] == 10 and session.is_dirty

    def test_a_draft_that_changed_while_the_question_waited_is_not_saved(self, app, cfg_root):
        # GIVEN: a change the tab doesn't show (it asks)
        dialogs = app.asker
        dialogs.answer = SAVE
        session = app.tabs.session
        app.tabs.edit_part((cfg_root / DEVICE_DIR / "card.jsonl").resolve())
        session.set_source_value(find_object(session, 5), "x", 11)
        app.tabs.activate_tab(app.tabs.find(TEST_DEVICE))
        open_device(app, OTHER_DEVICE)

        # WHEN: while the question waits, another file changes
        dialogs.on_ask = lambda _title: session.set_source_value(find_object(session, 1), "x", 12)
        assert not app.draftActions.save()

        # THEN: nothing written
        assert (cfg_root / DEVICE_DIR / "other.jsonl").read_text() == OTHER_JSONL


class TestRevert(TestBase):
    def test_revert_asks_and_loads_the_files_again(self, app):
        # GIVEN
        session = app.tabs.session
        session.set_source_value(find_object(session, 1), "x", 20)
        assert app.commands.enabledMap["revert"]

        # WHEN: cancelled
        app.commands.trigger("revert")

        # THEN
        assert app.asker.titles == ["Revert"] and session.is_dirty

        # WHEN
        app.asker.answer = DISCARD
        app.commands.trigger("revert")

        # THEN
        wait_until(lambda: not app.tabs.session.is_dirty)
        assert find_object(app.tabs.session, 1)["x"] == 10
        assert not app.commands.enabledMap["revert"]


class TestDeploy(TestBase):
    def test_lists_the_files_and_deletes_them_when_confirmed(self, app, plate):
        # GIVEN
        plate["files"] = ["old_page.jsonl", "old_font.ttf"]
        app.asker.answer = draft_actions.DELETE

        # WHEN
        app.commands.trigger("deploy_purge")

        # THEN
        wait_until(lambda: plate["deployments"])
        [(title, text)] = app.asker.asked
        assert title == "Deploy and remove other files"
        assert text.endswith("Delete them from the plate?\n\nold_font.ttf\nold_page.jsonl")
        assert plate["deployments"] == [True]

    def test_nothing_is_deployed_when_it_is_cancelled(self, app, plate):
        plate["files"] = ["old_page.jsonl"]

        app.commands.trigger("deploy_purge")

        wait_until(lambda: app.asker.asked)
        _idle(app)
        assert plate["deployments"] == []

    def test_without_other_files_it_deploys_without_asking(self, app, plate):
        app.commands.trigger("deploy_purge")

        wait_until(lambda: plate["deployments"])
        assert app.asker.asked == []
        assert plate["deployments"] == [False]

    def test_deploy_does_not_purge(self, app, plate):
        app.commands.trigger("deploy")

        wait_until(lambda: plate["deployments"])
        assert plate["deployments"] == [False]

    def test_are_disabled_while_the_editor_is_busy(self, app):
        busy = app.tabs.editor.busy

        busy.enter()
        app.commands.refresh()
        assert not app.commands.enabledMap["deploy"] and not app.commands.enabledMap["deploy_purge"]

        busy.leave()
        app.commands.refresh()
        assert app.commands.enabledMap["deploy"] and app.commands.enabledMap["deploy_purge"]

    def test_unsaved_changes_are_saved_first_or_left_out(self, app, plate, cfg_root):
        # GIVEN
        session = app.tabs.session
        session.set_source_value(find_object(session, 1), "x", 20)

        # WHEN: without the changes
        app.asker.answer = draft_actions.WITHOUT_CHANGES
        app.commands.trigger("deploy")

        # THEN
        wait_until(lambda: plate["deployments"])
        assert app.asker.titles == ["Deploy"] and session.is_dirty

        # WHEN: saved first
        app.asker.answer = draft_actions.SAVE_AND_DEPLOY
        _idle(app)
        app.commands.trigger("deploy")

        # THEN
        wait_until(lambda: len(plate["deployments"]) == 2)
        assert not session.is_dirty and '"x": 20' in (cfg_root / DEVICE_DIR / "page.jsonl").read_text()

    def test_a_tab_closed_while_the_question_waited_deploys_nothing(self, app, plate):
        session = app.tabs.session
        session.set_source_value(find_object(session, 1), "x", 20)
        app.asker.answer = draft_actions.WITHOUT_CHANGES
        app.asker.on_ask = lambda _title: app.tabs.close_tab(app.tabs.active)

        app.draftActions.deploy()

        assert plate["deployments"] == [] and app.tabs.tabs == []

    def test_a_failed_deployment_lists_every_problem_of_the_files(self, app, plate, monkeypatch, cfg_root):
        # GIVEN
        plate["fail"] = OutputGenerationError("p1b1: no such font")
        issues = [
            Issue(Severity.ERROR, "no such font", TEST_DEVICE, f"{DEVICE_DIR}/page.jsonl", 1, hints=("add it",)),
            Issue(Severity.WARNING, "unused", TEST_DEVICE),
        ]
        monkeypatch.setattr(draft_actions, "check_device_files", lambda config_manager, name: issues)

        # WHEN
        app.commands.trigger("deploy")

        # THEN
        wait_until(lambda: app.draftActions.deployProblems.count == 2)
        assert app.draftActions.deployProblemsDevice == TEST_DEVICE
        row = app.draftActions.deployProblems.data(app.draftActions.deployProblems.index(0, 0), _values_role(app))
        assert row["location"] == f"{DEVICE_DIR}/page.jsonl:1" and row["hints"] == ["add it"]
        assert Path(row["path"]) == (cfg_root / DEVICE_DIR / "page.jsonl").resolve()

        app.draftActions.clearDeployProblems()
        assert app.draftActions.deployProblems.count == 0 and app.draftActions.deployProblemsDevice == ""


def _values_role(app):
    from openhasp_config_manager.gui.quick.models import VALUES

    return VALUES

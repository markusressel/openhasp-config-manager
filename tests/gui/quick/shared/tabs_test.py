"""
The tabs of the devices (`Tabs`), without a window: each with its own `EditorState`, sharing drafts and plates. Ported from
`tests/gui/device_tabs_test.py` (what isn't about the panels of the widget window).
"""

import shutil
from pathlib import Path

import pytest

from openhasp_config_manager.gui.domain.draft.session import PlateSession
from openhasp_config_manager.processing.template_rendering import TemplateRenderError
from tests import TestBase
from tests.gui.helpers import EDITOR_JSONL, create_editor_cfg_root
from tests.gui.quick.shared.helpers import open_device
from tests.helpers import DEVICE_DIR, TEST_DEVICE

SECOND_DEVICE = "second_device"


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    """The editor config, with a copy of its device as a second one."""
    root = create_editor_cfg_root(tmp_path)
    shutil.copytree(root / DEVICE_DIR, root / "devices" / SECOND_DEVICE)
    (root / "devices" / SECOND_DEVICE / "editor.jsonl").write_text(EDITOR_JSONL.replace('"page": 9', '"page": 3'))
    return root


@pytest.fixture
def app(make_app, cfg_root):
    app = make_app(cfg_root)
    open_device(app, TEST_DEVICE)
    return app


def _label(app):
    session = app.tabs.session
    [component] = session.components
    return session.working_objects[component.key][0]


class TestDeviceTabs(TestBase):
    def test_opening_a_second_device_keeps_the_first_tab_with_its_page(self, app):
        # GIVEN
        tabs = app.tabs
        first = tabs.editor
        first.set_page(9)
        activations = []
        tabs.activeChanged.connect(lambda tab, previous: activations.append((tab.name, previous.name)))

        # WHEN
        open_device(app, SECOND_DEVICE)

        # THEN
        assert [tab.name for tab in tabs.tabs] == [TEST_DEVICE, SECOND_DEVICE]
        assert tabs.editor is not first
        assert tabs.editor.current_index == 3
        assert first.current_index == 9
        assert first.session is app.drafts.sessions[tabs.find(TEST_DEVICE).session_key]
        assert activations == [(SECOND_DEVICE, TEST_DEVICE)]
        assert tabs.activeId == f"dev:{SECOND_DEVICE}"
        assert tabs.model.keys() == [f"dev:{TEST_DEVICE}", f"dev:{SECOND_DEVICE}"]

    def test_switching_back_does_not_load_the_device_again(self, app, monkeypatch):
        # GIVEN
        from openhasp_config_manager.gui.domain.draft import files

        first = app.tabs.editor
        first.set_page(9)
        session = app.tabs.session
        open_device(app, SECOND_DEVICE)
        loads = []
        monkeypatch.setattr(files, "load_device", lambda *args: loads.append(args))

        # WHEN
        app.tabs.openDevice(TEST_DEVICE)

        # THEN
        assert app.tabs.active.name == TEST_DEVICE
        assert app.tabs.editor is first and app.tabs.session is session
        assert first.current_index == 9
        assert app.tabs.message["kind"] == ""
        assert loads == []

    def test_the_plates_and_the_session_follow_the_active_tab(self, app):
        # GIVEN
        open_device(app, SECOND_DEVICE)

        # WHEN
        app.tabs.activate(f"dev:{TEST_DEVICE}")

        # THEN
        assert app.plates.active == TEST_DEVICE
        assert app.plates.active_connection is app.plates.get(TEST_DEVICE)
        assert app.ui_session.session.selected_device == TEST_DEVICE
        assert [tab.device for tab in app.ui_session.session.open_tabs] == [TEST_DEVICE, SECOND_DEVICE]
        assert app.ui_session.session.active_tab == 0

    def test_a_closed_tab_keeps_its_draft(self, app):
        # GIVEN
        open_device(app, SECOND_DEVICE)
        app.tabs.session.set_source_value(_label(app), "x", 42)
        tab = app.tabs.active

        # WHEN
        app.tabs.close(tab.id)

        # THEN
        assert [tab.name for tab in app.tabs.tabs] == [TEST_DEVICE]
        assert app.tabs.active.name == TEST_DEVICE
        assert app.drafts.sessions[tab.session_key].is_dirty

        # WHEN
        open_device(app, SECOND_DEVICE)

        # THEN
        assert _label(app)["x"] == 42

    def test_closing_the_last_tab_leaves_the_spare_editor_and_asks_to_select_a_device(self, app, qapp):
        # GIVEN
        tabs = app.tabs
        editor = tabs.editor

        # WHEN
        tabs.close_tab(tabs.active)

        # THEN: the editor of the last tab is kept, without a draft
        assert tabs.tabs == [] and tabs.hasTabs is False
        assert tabs.editor is editor and editor.session is None and editor.hasSession is False
        assert tabs.session is None
        assert (tabs.message["kind"], tabs.message["title"]) == ("message", "Select a device")
        assert app.plates.names == []

        # WHEN
        open_device(app, TEST_DEVICE)

        # THEN
        assert tabs.message["kind"] == ""
        assert tabs.editor is editor and editor.session is not None

    def test_the_editor_of_a_closed_tab_is_deleted_after_the_next_one_is_active(self, app, qapp):
        from PyQt6 import sip
        from PyQt6.QtCore import QCoreApplication, QEvent

        # GIVEN
        open_device(app, SECOND_DEVICE)
        closed = app.tabs.editor
        seen = []
        app.tabs.activeChanged.connect(lambda *_: seen.append(sip.isdeleted(closed)))

        # WHEN
        app.tabs.close_tab(app.tabs.active)
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

        # THEN
        assert seen == [False]
        assert sip.isdeleted(closed)

    def test_the_title_of_a_tab_marks_unsaved_changes(self, app):
        # GIVEN
        tab = app.tabs.active
        assert app.tabs.title(tab) == TEST_DEVICE

        # WHEN
        app.tabs.session.set_source_value(_label(app), "x", 42)

        # THEN
        assert app.tabs.title(tab) == f"{TEST_DEVICE} •"
        [(key, row)] = app.tabs.model.rows
        assert (key, row["title"], row["dirty"], row["isPart"]) == (tab.id, TEST_DEVICE, True, False)
        assert "unsaved changes" in row["tooltip"]

    def test_moving_a_tab_is_remembered(self, app):
        # GIVEN
        open_device(app, SECOND_DEVICE)

        # WHEN
        app.tabs.move(1, 0)

        # THEN
        assert app.tabs.model.keys() == [f"dev:{SECOND_DEVICE}", f"dev:{TEST_DEVICE}"]
        assert [tab.device for tab in app.ui_session.session.open_tabs] == [SECOND_DEVICE, TEST_DEVICE]


class TestLoading(TestBase):
    def test_a_device_whose_pages_can_not_be_rendered_shows_why_and_retries(self, make_app, cfg_root, monkeypatch):
        # GIVEN
        app = make_app(cfg_root)
        monkeypatch.setattr(PlateSession, "_render_from_disk", _fail_rendering)

        # WHEN
        app.tabs.openDevice(TEST_DEVICE)

        # THEN
        message = app.tabs.message
        assert (message["kind"], message["title"]) == ("error", f"Could not load {TEST_DEVICE}")
        assert "Unknown variable 'nope'" in message["text"]
        assert [action["id"] for action in message["actions"]] == ["retry"]
        assert "Unknown variable 'nope'" in app.config.load_error["message"]
        assert app.tabs.session is None

        # WHEN: it can be rendered again
        monkeypatch.undo()
        app.tabs.messageAction("retry")

        # THEN
        assert app.tabs.message["kind"] == ""
        assert app.tabs.session is not None and app.config.load_error is None

    def test_without_devices_the_message_offers_to_reload(self, make_app, tmp_path):
        # GIVEN
        root = create_editor_cfg_root(tmp_path)
        shutil.rmtree(root / DEVICE_DIR)

        # WHEN
        app = make_app(root)

        # THEN
        assert app.config.state == "empty"
        message = app.tabs.message
        assert (message["kind"], message["title"]) == ("message", "No devices found")
        assert [action["id"] for action in message["actions"]] == ["reload"]


class _Deferred:
    """A `Background` whose loads run at once but report only when the test lets them (`finish`), in any order."""

    def __init__(self):
        self.pending = []

    def __call__(self, work, on_success, on_error):
        try:
            result = work()
        except Exception as ex:
            self.pending.append(lambda error=ex: on_error(error))
            return
        self.pending.append(lambda: on_success(result))

    def finish(self, index: int = 0):
        self.pending.pop(index)()


class TestStaleLoads(TestBase):
    def test_a_load_that_was_started_anew_is_dropped_and_a_reload_after_changes_goes_on(self, make_app, cfg_root):
        # GIVEN: the device loads, the file changes, and it loads anew
        background = _Deferred()
        app = make_app(cfg_root, background=background)
        background.finish()
        editor_file = cfg_root / DEVICE_DIR / "editor.jsonl"
        app.tabs.openDevice(TEST_DEVICE)
        editor_file.write_text(EDITOR_JSONL.replace('"x": 10', '"x": 77'))
        app.tabs.load_device(TEST_DEVICE)

        # WHEN: the newer load reports first, then the older one
        background.finish(1)
        background.finish(0)

        # THEN: the newer one is shown
        assert _label(app)["x"] == 77

        # WHEN: the file changes, and while the device reloads it is loaded anew (which reports first), and it changes again
        app.tabs.editor.set_page(9)
        editor_file.write_text(EDITOR_JSONL.replace('"x": 10', '"x": 5'))
        app.tabs.reload_files({editor_file})
        app.tabs.load_device(TEST_DEVICE)
        background.finish(1)
        editor_file.write_text(EDITOR_JSONL.replace('"x": 10', '"x": 6'))
        app.tabs.reload_files({editor_file})
        background.finish(0)

        # THEN: the reload was dropped, and the change meanwhile is loaded
        assert _label(app)["x"] == 5
        assert len(background.pending) == 1
        background.finish()
        assert _label(app)["x"] == 6 and app.tabs.editor.current_index == 9
        assert background.pending == [] and app.tabs.page_after_reload == {}


class TestUndoPerFile(TestBase):
    SHARED_JSONL = '{"page": 1, "id": 5, "obj": "label", "text": "shared"}\n'

    @pytest.fixture
    def cfg_root(self, cfg_root) -> Path:
        """Both devices also show a file of the common folder."""
        (cfg_root / "common" / "shared.jsonl").write_text(self.SHARED_JSONL)
        for name in [TEST_DEVICE, SECOND_DEVICE]:
            (cfg_root / "devices" / name / "boot.cmd").write_text("run L:/common_shared.jsonl\nrun L:/editor.jsonl\n")
        return cfg_root

    def test_undo_of_an_edit_of_several_files_is_refused_in_a_tab_that_does_not_show_all_newer_changes(self, app):
        # GIVEN: an edit of the shared file and of the own file of the first device, then another one of its own file
        session = app.tabs.session
        shared, own = session.components
        with session.edit("Change both"):
            session.set_source_value(session.working_objects[shared.key][0], "text", "changed")
            session.set_source_value(session.working_objects[own.key][0], "x", 41)
        session.set_source_value(session.working_objects[own.key][0], "x", 42)
        open_device(app, SECOND_DEVICE)
        editor = app.tabs.editor
        failed = []
        app.status.failed.connect(lambda description, error: failed.append(error))

        # THEN: the Undo of the second tab says what it would undo, and why it can't
        assert editor.undoAction["text"] == "Undo Change both"
        assert "Refused: devices/test_device/editor.jsonl changed since" in editor.undoAction["tip"]

        # WHEN
        editor.undo()

        # THEN
        assert len(failed) == 1 and "devices/test_device/editor.jsonl changed since" in failed[0]
        assert session.working_objects[own.key][0]["x"] == 42


def _fail_rendering(*args):
    raise TemplateRenderError("Unknown variable 'nope' in the variable 'index': {{ nope.index }}")


class TestActiveEditor(TestBase):
    def test_python_follows_the_editor_of_the_active_tab(self, app):
        from openhasp_config_manager.gui.quick.shared.follow import ActiveEditor

        # GIVEN
        pages = []
        follower = ActiveEditor(app.tabs, [("pageChanged", lambda: pages.append(app.tabs.editor.current_index))])
        first = app.tabs.editor
        open_device(app, SECOND_DEVICE)
        pages.clear()

        # WHEN: the editor in the background and the active one change their page
        first.set_page(1)
        app.tabs.editor.set_page(2)

        # THEN
        assert pages == [2]
        assert follower.editor is app.tabs.editor
        follower.stop()

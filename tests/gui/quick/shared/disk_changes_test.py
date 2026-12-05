"""
Changes on disk (an LLM or an editor edits the config directory while the window runs): `ConfigDirectory` sees them,
`Tabs` decides what the drafts do. Ported from `tests/gui/disk_changes_test.py` (what isn't Save or the state file).
"""

from pathlib import Path

import pytest

from openhasp_config_manager.gui.domain.draft.session import PlateSession
from openhasp_config_manager.processing.template_rendering import TemplateRenderError
from tests import TestBase
from tests.gui.helpers import EDITOR_JSONL, create_editor_cfg_root, qwait, wait_until
from tests.gui.quick.shared.helpers import open_device
from tests.helpers import DEVICE_DIR, TEST_DEVICE


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    return create_editor_cfg_root(tmp_path)


@pytest.fixture
def app(make_app, cfg_root):
    app = make_app(cfg_root, watch=True)
    open_device(app, TEST_DEVICE)
    return app


@pytest.fixture
def editor_file(cfg_root) -> Path:
    return cfg_root / DEVICE_DIR / "editor.jsonl"


def _label(app):
    session = app.tabs.session
    [component] = session.components
    return session.working_objects[component.key][0]


class TestChangesOnDisk(TestBase):
    def test_a_draft_without_changes_follows_the_files_on_the_same_page(self, app, editor_file):
        # GIVEN
        app.tabs.editor.set_page(9)

        # WHEN
        editor_file.write_text(EDITOR_JSONL.replace('"x": 10', '"x": 77'))

        # THEN
        wait_until(lambda: _label(app)["x"] == 77)
        assert app.tabs.editor.current_index == 9
        assert app.tabs.diskChanges.shown is False

    def test_a_draft_with_changes_is_kept_and_a_banner_offers_to_reload(self, app, editor_file):
        # GIVEN
        app.tabs.session.set_source_value(_label(app), "x", 20)

        # WHEN
        editor_file.write_text(EDITOR_JSONL.replace('"x": 10', '"x": 77'))

        # THEN
        banner = app.tabs.diskChanges
        wait_until(lambda: banner.shown)
        assert banner.text == "Changed on disk since this draft was loaded: devices/test_device/editor.jsonl"
        assert _label(app)["x"] == 20 and app.tabs.session.is_dirty

        # WHEN
        banner.reload()

        # THEN
        assert not app.tabs.session.is_dirty
        assert _label(app)["x"] == 77
        assert banner.shown is False

    def test_changes_of_another_device_do_not_affect_a_draft(self, app, cfg_root):
        # GIVEN
        other = cfg_root / "devices" / "other_device"
        other.mkdir()
        app.tabs.session.set_source_value(_label(app), "x", 20)

        # WHEN
        (other / "page.jsonl").write_text(EDITOR_JSONL)
        qwait(900)

        # THEN
        assert app.tabs.diskChanges.shown is False
        assert _label(app)["x"] == 20

    def test_what_the_app_wrote_is_not_a_change_by_someone_else(self, app, editor_file):
        # GIVEN
        changes, written = [], []
        app.config.changedOnDisk.connect(changes.append)
        app.config.written.connect(written.append)
        text = EDITOR_JSONL.replace('"x": 10', '"x": 30')

        # WHEN
        app.config.wrote(editor_file, text)
        editor_file.write_text(text)
        qwait(900)

        # THEN
        assert changes == []
        assert written == [{editor_file.resolve()}]
        assert _label(app)["x"] == 10

    def test_a_file_that_can_not_be_loaded_keeps_what_is_shown(self, app, editor_file):
        # GIVEN
        failures = []
        app.status.failed.connect(lambda description, error: failures.append(description))

        # WHEN
        editor_file.write_text('{"page": 9, "id": }')

        # THEN
        wait_until(lambda: failures)
        assert failures[0] == f"Reloading {TEST_DEVICE} after a change on disk"
        assert app.tabs.active.device is not None
        assert _label(app)["x"] == 10
        assert "editor.jsonl" in app.config.load_error["message"]

        # WHEN: an object is not closed yet (written halfway)
        failures.clear()
        editor_file.write_text(EDITOR_JSONL + '{"page": 9, "id": 3,')

        # THEN
        wait_until(lambda: failures)
        assert _label(app)["x"] == 10

        # WHEN: the file is fixed
        editor_file.write_text(EDITOR_JSONL.replace('"x": 10', '"x": 5'))

        # THEN
        wait_until(lambda: _label(app)["x"] == 5)

    def test_pages_that_can_not_be_rendered_keep_what_is_shown(self, app, editor_file, monkeypatch):
        # GIVEN
        failures = []
        app.status.failed.connect(lambda description, error: failures.append(error))
        monkeypatch.setattr(PlateSession, "_render_from_disk", _fail_rendering)

        # WHEN
        editor_file.write_text(EDITOR_JSONL.replace('"x": 10', '"x": 77'))

        # THEN
        wait_until(lambda: failures)
        assert "Unknown variable 'nope'" in failures[0]
        assert _label(app)["x"] == 10
        assert "Unknown variable 'nope'" in app.config.load_error["message"]
        assert app.tabs.session.changes() == []

    def test_a_tab_in_the_background_follows_the_files_when_it_is_shown_again(self, app, cfg_root, editor_file):
        # GIVEN: a second device in the active tab
        second = cfg_root / "devices" / "second_device"
        second.mkdir()
        for name in ["config.json", "boot.cmd", "editor.jsonl"]:
            (second / name).write_text((cfg_root / DEVICE_DIR / name).read_text())
        app.config.reload()
        open_device(app, "second_device")
        changes = []
        app.config.changedOnDisk.connect(changes.append)

        # WHEN
        editor_file.write_text(EDITOR_JSONL.replace('"x": 10', '"x": 77'))
        wait_until(lambda: changes)

        # THEN
        first = app.tabs.find(TEST_DEVICE)
        assert first.changed_files == {editor_file.resolve()}

        # WHEN
        app.tabs.activate_tab(first)

        # THEN
        assert first.changed_files == set()
        assert _label(app)["x"] == 77


def _fail_rendering(*args):
    raise TemplateRenderError("Unknown variable 'nope' in the variable 'index': {{ nope.index }}")

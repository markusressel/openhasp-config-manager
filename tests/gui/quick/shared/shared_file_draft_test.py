"""
A page file of the `common` folder that two devices run, in `App` without a window: a device opened after an edit of it
shows the draft of the file, and Revert in its tab reverts the file for both. Ported from `TestWindow` of
`tests/gui/config_draft_test.py`.
"""

from pathlib import Path

import pytest

from openhasp_config_manager.gui.quick.window.dialogs import DISCARD
from tests import TestBase
from tests.gui.helpers import wait_until
from tests.gui.quick.shared.helpers import open_device
from tests.helpers import DEVICE_DIR, TEST_CFG_ROOT, TEST_DEVICE, copy_test_config

OTHER_DEVICE = "other_device"

BOOT_CMD = "run L:/common_shared.jsonl\n"

SHARED_JSONL = '{"page": 2, "id": 2, "obj": "label", "text": "two"}\n'


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    config = (TEST_CFG_ROOT / DEVICE_DIR / "config.json").read_text()
    return copy_test_config(
        tmp_path,
        {
            "common/shared.jsonl": SHARED_JSONL,
            f"{DEVICE_DIR}/boot.cmd": BOOT_CMD,
            f"devices/{OTHER_DEVICE}/config.json": config,
            f"devices/{OTHER_DEVICE}/boot.cmd": BOOT_CMD,
        },
    )


def _label(session) -> dict:
    return next(obj for objects in session.working_objects.values() for obj in objects if obj.get("id") == 2)


class TestSharedFile(TestBase):
    def test_another_device_shows_the_draft_of_a_shared_file_and_reverting_it_reverts_the_file(self, make_app, cfg_root):
        # GIVEN: an edit of the shared file through the test device
        app = make_app(cfg_root)
        first = open_device(app, TEST_DEVICE).editor.session
        first.set_source_value(_label(first), "text", "changed")

        # WHEN
        second = open_device(app, OTHER_DEVICE).editor.session

        # THEN: the other device shows the draft, with unsaved changes
        assert second is not first
        assert _label(second)["text"] == "changed"
        assert second.is_dirty and app.commands.enabledMap["save"]

        # WHEN: Revert in its tab
        app.asker.answer = DISCARD
        app.commands.trigger("revert")

        # THEN: the file is as on disk again, for both devices
        wait_until(lambda: app.tabs.session is not None and not app.tabs.session.is_dirty)
        assert app.asker.titles == ["Revert"]
        assert _label(app.tabs.session)["text"] == "two"
        assert not first.is_dirty
        assert _label(first)["text"] == "two"

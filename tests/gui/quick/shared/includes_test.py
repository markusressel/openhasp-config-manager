"""
Included objects in an `EditorState` outside of part mode, without a window: they are shown but can't be moved or changed
(the actions say why), and Live preview sends them and deletes the instances that are gone. Ported from
`tests/gui/page_layout_editor/includes_test.py` (the properties of included objects are in `properties/inspector_test.py`).
"""

import pytest
from PyQt6.QtGui import QGuiApplication

from openhasp_config_manager.gui.quick.window.dialogs import YES
from tests import TestBase
from tests.gui.helpers import wait_until
from tests.gui.quick.support.editor_files import DOT_INCLUDE, DOT_JSONL, EDITOR_JSONL, _sent_objects
from tests.gui.quick.shared.helpers import page_object


def _start_live_preview(editor, plate):
    editor.plate.setLive(True)
    wait_until(lambda: plate.calls and plate.calls[-1] == ("set_page", 9) and not editor.busy.busy)


class TestIncludedObjects(TestBase):
    @pytest.fixture
    def editor_files(self):
        return {
            "common/parts/dot.jsonl": DOT_JSONL,
            "devices/test_device/editor.jsonl": EDITOR_JSONL + DOT_INCLUDE,
        }

    def _select(self, editor, obj_id: int):
        editor.set_edit_mode(True)
        obj = page_object(editor, obj_id)
        editor.select([obj])
        return obj

    def test_included_objects_are_shown_but_cant_be_dragged(self, editor):
        # WHEN
        editor.set_edit_mode(True)

        # THEN
        assert (page_object(editor, 20)["x"], page_object(editor, 21)["text"]) == (200, "21")
        assert editor.is_shown(page_object(editor, 20))
        assert editor.is_movable(page_object(editor, 20)) is False
        assert editor.is_movable(page_object(editor, 1)) is True

    def test_the_actions_leave_included_objects_alone_and_explain_why(self, editor, dialogs):
        # GIVEN
        failures = []
        editor.status.failed.connect(lambda *args: failures.append(args))
        messages = []
        editor.messageRequested.connect(lambda uid, text: messages.append(text))
        dialogs.answer = YES
        QGuiApplication.clipboard().setText("nothing")
        obj = self._select(editor, 20)

        # WHEN
        editor.objects.nudge_selected(1, 0)
        editor.objects.use_pixel_positions()
        editor.objects.duplicate_selected()
        editor.objects.copy_selected()
        editor.objects.remove_selected()

        # THEN
        assert [failure[0] for failure in failures] == [
            "Moving p9b20",
            "Using pixels for p9b20",
            "Duplicating p9b20",
            "Copying p9b20",
            "Removing p9b20",
        ]
        assert failures[0][1] == "an !include puts it into the file: change it in the part, or the vars of the !include"
        assert messages[0].startswith("p9b20 can't be changed here:\nIt is included from common/parts/dot.jsonl:1")
        assert len(messages) == 5
        assert dialogs.titles == []
        assert QGuiApplication.clipboard().text() == "nothing"
        assert any(other is obj for other in editor.page_objects)
        assert editor.session.is_dirty is False
        assert editor.session.undo_description is None

    def test_the_live_preview_sends_the_included_objects_too(self, editor, plate, async_loop):
        # WHEN
        _start_live_preview(editor, plate)

        # THEN
        assert {(9, 1), (9, 20), (9, 21)} <= set(_sent_objects(plate))

    def test_the_live_preview_deletes_the_removed_instances(self, editor, plate, async_loop):
        # GIVEN
        _start_live_preview(editor, plate)
        obj = self._select(editor, 20)
        plate.clear()

        # WHEN
        editor.session.set_directive_value(obj, "for", {"id": [20]})

        # THEN
        wait_until(lambda: plate.calls)
        assert plate.calls == [("delete_object_id", 9, 21)]


class TestHighlightedFile(TestBase):
    def test_removing_an_object_while_its_file_is_highlighted(self, editor, dialogs):
        # GIVEN
        editor.set_edit_mode(True)
        editor.highlight_component(next(c.key for c in editor.session.components if c.path.name == "editor.jsonl"))
        editor.select([page_object(editor, 1)])
        dialogs.answer = YES

        # WHEN
        editor.objects.remove_selected()

        # THEN
        assert [obj["id"] for obj in editor.page_objects if obj.get("page") == 9] == [2]
        assert editor.selected == []

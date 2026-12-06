"""
Part mode of an `EditorState` (the editor of a part tab), without a window. Ported from
`tests/gui/page_layout_editor/part_mode_test.py`.
"""

import pytest
from PyQt6.QtGui import QGuiApplication

from openhasp_config_manager.gui.domain.draft.part_focus import PartFocus
from openhasp_config_manager.gui.quick.window.dialogs import CANCEL, YES
from tests import TestBase
from tests.gui.quick.support.editor_files import DOT_INCLUDE, DOT_JSONL, EDITOR_JSONL
from tests.gui.quick.shared.helpers import page_object, selected_ids

PIN_INCLUDE = '{"!include": "common/parts/pin.jsonl", "for": {"id": [40, 41]}}\n'
# a part with pixel positions, two instances
PIN_JSONL = '{"page": 9, "id": "{{ id }}", "obj": "label", "x": 5, "y": 7, "text": "{{ id }}"}\n'


class TestPartMode(TestBase):
    @pytest.fixture
    def editor_files(self):
        return {
            "common/parts/dot.jsonl": DOT_JSONL,
            "common/parts/pin.jsonl": PIN_JSONL,
            "devices/test_device/editor.jsonl": EDITOR_JSONL + DOT_INCLUDE + PIN_INCLUDE,
        }

    def _focus(self, editor, instance):
        editor.set_data(editor.session, editor.pages_data, focus=PartFocus(editor.session, instance))
        editor.set_edit_mode(True)

    def _edit_part_of(self, editor, obj_id: int):
        """ "Edit the part" of an object, and show the part like the part tab `Tabs` opens for it."""
        requested = []
        editor.editPartRequested.connect(lambda part, instance: requested.append((part, instance)))
        editor.edit_part_of(page_object(editor, obj_id))
        [(_part, instance)] = requested
        self._focus(editor, instance)

    def test_edit_the_part_asks_for_part_mode_where_only_the_instance_can_be_changed(self, editor, tmp_path):
        # WHEN
        self._edit_part_of(editor, 21)

        # THEN
        assert editor.part_mode.part == (tmp_path / "cfg/common/parts/dot.jsonl").resolve()
        bar = editor.partBar
        assert (bar["shown"], bar["path"], bar["current"], bar["alone"]) == (True, "common/parts/dot.jsonl", 1, False)
        assert bar["instances"][1] == "devices/test_device/editor.jsonl:4 (id=21)"
        selectable = {obj["id"]: editor.is_selectable(obj) for obj in editor.page_objects if obj.get("page") == 9}
        assert (selectable[21], selectable[20], selectable[1], selectable[40]) == (True, False, False, False)
        assert editor.target_component == str(editor.part_mode.part)

    def test_only_the_objects_of_the_instance_are_shown_unless_the_page_is_shown(self, editor):
        # GIVEN
        fits = []
        editor.fitRequested.connect(lambda: fits.append(True))

        # WHEN
        self._edit_part_of(editor, 21)

        # THEN
        assert {obj.get("id") for obj in editor.page_objects} == {1, 2, 20, 21, 40, 41}
        assert [obj["id"] for obj in editor.page_objects if editor.is_shown(obj)] == [21]
        assert fits == [True]

        # WHEN
        editor.setShowPage(True)

        # THEN: the page around it, dimmed
        assert editor.partBar["showPage"] is True
        assert all(editor.is_shown(obj) for obj in editor.page_objects)
        assert [obj["id"] for obj in editor.page_objects if editor.is_dimmed(obj)] == [1, 2, 20, 40, 41]
        assert fits == [True, True]

    def test_an_edit_in_the_instance_changes_every_instance_and_done_asks_to_close_the_tab(self, editor):
        # GIVEN
        self._edit_part_of(editor, 21)
        done = []
        editor.partDoneRequested.connect(lambda: done.append(True))

        # WHEN
        editor.editing.set_source_value(page_object(editor, 21), "text", "-{{ id }}")

        # THEN
        assert (page_object(editor, 20)["text"], page_object(editor, 21)["text"]) == ("-20", "-21")
        assert editor.session.is_dirty is True

        # WHEN
        editor.partDone()

        # THEN
        assert done == [True]

    def test_another_instance_can_be_chosen(self, editor):
        # GIVEN
        self._edit_part_of(editor, 21)
        focus = editor.part_focus

        # WHEN
        editor.chooseInstance(0)

        # THEN: in the same part mode, which the tab owns
        assert editor.part_focus is focus
        assert (editor.is_selectable(page_object(editor, 20)), editor.is_selectable(page_object(editor, 21))) == (True, False)
        assert [obj["id"] for obj in editor.page_objects if editor.is_shown(obj)] == [20]
        assert editor.partBar["current"] == 0

    def test_nudging_moves_the_objects_of_every_instance(self, editor):
        # GIVEN
        self._edit_part_of(editor, 41)
        assert editor.is_movable(page_object(editor, 41)) is True

        # WHEN
        editor.select([page_object(editor, 41)])
        editor.objects.nudge_selected(3, 0)

        # THEN
        assert (page_object(editor, 40)["x"], page_object(editor, 41)["x"]) == (8, 8)

    def test_using_pixels_asks_first_because_every_instance_gets_them(self, editor, dialogs):
        # GIVEN
        self._edit_part_of(editor, 21)
        editor.select([page_object(editor, 21)])
        dialogs.answers = [CANCEL, YES]

        # WHEN: cancelled
        editor.objects.use_pixel_positions()

        # THEN
        assert dialogs.titles == ["Use pixels in the part"]
        assert editor.session.is_dirty is False

        # WHEN
        editor.objects.use_pixel_positions()

        # THEN: the pixels of this instance, in every instance
        assert editor.session.source_of(page_object(editor, 21))["x"] == 210
        assert page_object(editor, 20)["x"] == 210

    def test_copying_is_refused(self, editor):
        # GIVEN
        failures = []
        editor.status.failed.connect(lambda *args: failures.append(args))
        QGuiApplication.clipboard().setText("nothing")
        self._edit_part_of(editor, 21)
        editor.select([page_object(editor, 21)])

        # WHEN
        editor.objects.copy_selected()

        # THEN
        assert failures == [
            ("Copying p9b21", "the objects of a part need the variables of their instance: duplicate them instead")
        ]
        assert QGuiApplication.clipboard().text() == "nothing"

    def test_the_objects_outside_of_the_instance_cant_be_selected(self, editor):
        # GIVEN
        self._edit_part_of(editor, 21)
        editor.select([page_object(editor, 21)])

        # WHEN
        editor.select([page_object(editor, 1)])

        # THEN
        assert editor.selected == []

    def test_part_mode_shows_the_page_of_its_instance(self, editor, tmp_path):
        # GIVEN
        editor.set_page(1)
        [first, _second] = editor.session.part_instances(tmp_path / "cfg/common/parts/pin.jsonl")

        # WHEN
        self._focus(editor, first)

        # THEN
        assert editor.current_index == 9
        assert (editor.is_selectable(page_object(editor, 40)), editor.is_selectable(page_object(editor, 41))) == (True, False)
        assert editor.partBar["hint"] != ""

    def test_pasting_into_the_part(self, editor):
        # GIVEN: a plain object copied
        editor.set_edit_mode(True)
        editor.select([page_object(editor, 1)])
        editor.objects.copy_selected()
        self._edit_part_of(editor, 21)

        # WHEN
        editor.objects.paste()

        # THEN: in every instance, selected in the one that is shown
        assert "label" in QGuiApplication.clipboard().text()
        [pasted] = editor.selected
        assert editor.session.source_of(pasted)["id"] == "{{ id + 1 }}"
        assert editor.session.instance_of(pasted) == editor.part_mode
        assert (pasted["id"], page_object(editor, 21)["id"]) == (22, 21)
        assert editor.undoAction["text"] == "Undo Paste 1 object into the part"
        assert selected_ids(editor) == [22]

    def test_a_shared_part_says_which_devices_saving_changes(self, editor):
        # WHEN
        self._edit_part_of(editor, 21)

        # THEN
        assert editor.partBar["hint"] == (
            "A shared part: saving it changes every device that includes it (1 file of 1 device: test_device). "
            "Only the instances of test_device are shown."
        )

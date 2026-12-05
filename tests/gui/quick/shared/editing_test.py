"""
Editing the objects of a page through an `EditorState` and its `ObjectActions`, without a window. Ported from
`tests/gui/page_layout_editor/editing_test.py` (what tests logic; the preview's drawing and dragging stay there).
"""

from PyQt6.QtGui import QGuiApplication

from openhasp_config_manager.gui.quick.window.dialogs import YES
from tests import TestBase
from tests.gui.helpers import wait_until
from tests.gui.quick.shared.helpers import page_object, selected_ids


def _select(editor, *ids: int):
    editor.set_edit_mode(True)
    editor.select([page_object(editor, obj_id) for obj_id in ids])


class TestCopyPaste(TestBase):
    def test_copy_puts_the_sources_on_the_clipboard(self, editor):
        # WHEN
        _select(editor, 1)
        editor.objects.copy_selected()

        # THEN
        assert QGuiApplication.clipboard().text() == '{"page": 9, "id": 1, "obj": "label", "text": "A", "x": 10}\n'

    def test_repeated_pastes_next_to_the_original_cascade_and_select_the_copy(self, editor):
        # GIVEN
        _select(editor, 1)
        editor.objects.copy_selected()

        # WHEN
        editor.objects.paste()
        editor.objects.paste()

        # THEN
        pasted = [obj for obj in editor.page_objects if obj.get("id") in (3, 4)]
        assert [(obj["x"], obj["text"]) for obj in pasted] == [(20, "A"), (30, "A")]
        assert selected_ids(editor) == [4]
        assert editor.session.is_dirty
        assert editor.dirty is True

    def test_paste_goes_to_the_position_given(self, editor):
        # GIVEN
        _select(editor, 1)
        editor.objects.copy_selected()

        # WHEN
        editor.set_page(1)
        editor.objects.paste(position=(200, 100))

        # THEN
        pasted = editor.working_objects[editor.target_component][-1]
        assert (pasted["page"], pasted["x"], pasted["y"]) == (1, 200, 100)

    def test_paste_of_other_text_reports_it(self, editor):
        # GIVEN
        failures = []
        editor.status.failed.connect(lambda *args: failures.append(args))
        QGuiApplication.clipboard().setText("hello")

        # WHEN
        editor.objects.paste()

        # THEN
        assert failures == [("Pasting", "the clipboard holds no openHASP objects (JSONL)")]
        assert editor.session.is_dirty is False


class TestLockedPosition(TestBase):
    def _lock(self, editor, obj_id: int):
        editor.set_edit_mode(True)
        obj = page_object(editor, obj_id)
        editor.session.set_source_value(obj, "x", "10%")
        return obj

    def test_nudging_a_locked_object_explains_it_next_to_it(self, editor):
        # GIVEN
        obj = self._lock(editor, 2)
        editor.select([obj])
        failures, messages = [], []
        editor.status.failed.connect(lambda *args: failures.append(args))
        editor.messageRequested.connect(lambda uid, text: messages.append((uid, text)))

        # WHEN
        editor.objects.nudge_selected(1, 0)

        # THEN
        assert [description for description, _ in failures] == ["Moving p9b2"]
        assert messages == [
            (
                editor.session.object_uid(obj),
                "p9b2 can't be moved:\nx is a percentage: 10%\n"
                "To move it, use pixels for x/y in the properties: this replaces the template or percentage.",
            )
        ]
        assert editor.session.source_of(obj)["x"] == "10%"

    def test_use_pixel_positions_makes_the_selected_objects_movable(self, editor):
        # GIVEN
        obj = self._lock(editor, 2)
        x = obj["x"]
        editor.select([obj])
        assert editor.is_movable(obj) is False

        # WHEN
        editor.objects.use_pixel_positions()

        # THEN
        assert editor.session.source_of(obj)["x"] == x
        assert editor.is_movable(obj) is True


class TestMove(TestBase):
    def test_a_drag_moves_in_whole_pixels_in_one_step(self, editor):
        # GIVEN
        first, second = page_object(editor, 1), page_object(editor, 2)

        # WHEN: the preview's coordinates are reals
        editor.objects.move([(first, 40.6, 12.2), (second, 3.0, 4.9)])

        # THEN
        assert (editor.session.source_of(first)["x"], editor.session.source_of(first)["y"]) == (40, 12)
        assert isinstance(editor.session.source_of(second)["x"], int)
        assert editor.undoAction["text"] == "Undo Move 2 objects"

    def test_a_drag_never_replaces_a_template_or_percentage(self, editor):
        # GIVEN
        locked = page_object(editor, 2)
        editor.session.set_source_value(locked, "x", "10%")
        free = page_object(editor, 1)
        failures, messages = [], []
        editor.status.failed.connect(lambda *args: failures.append(args))
        editor.messageRequested.connect(lambda uid, text: messages.append(uid))

        # WHEN
        editor.objects.move([(free, 30, 0), (locked, 50, 0)])

        # THEN
        assert editor.session.source_of(locked)["x"] == "10%"
        assert editor.session.source_of(free)["x"] == 30
        assert [description for description, _ in failures] == ["Moving p9b2"]
        assert messages == [editor.session.object_uid(locked)]
        assert editor.undoAction["text"] == "Undo Move p9b1"


class TestDraftChanges(TestBase):
    def test_a_change_of_values_refreshes_and_adding_reloads_the_page(self, editor):
        # GIVEN
        changes = []
        editor.objectsChanged.connect(changes.append)
        _select(editor, 1)

        # WHEN
        editor.objects.nudge_selected(1, 0)
        editor.objects.duplicate_selected()

        # THEN
        assert changes == ["refresh", "reload"]
        assert selected_ids(editor) == [3]

    def test_a_new_page_drops_the_selection(self, editor):
        # GIVEN
        _select(editor, 1, 2)
        assert editor.selection == [editor.session.object_uid(page_object(editor, i)) for i in (1, 2)]

        # WHEN
        editor.goToPage(1)

        # THEN
        assert (editor.page, editor.pageLabel, editor.selected) == (1, "Page 1", [])

    def test_listeners_never_see_a_selection_of_removed_objects(self, editor, dialogs):
        # GIVEN: a listener that reads the selection (like the state file)
        dialogs.answer = YES
        _select(editor, 1, 2)
        seen = []
        editor.stateChanged.connect(lambda: seen.append(editor.selection))

        # WHEN (this raised a KeyError: the page was built again while the removed objects were still selected)
        editor.objects.remove_selected()

        # THEN
        assert editor.selected == []
        assert seen and seen[-1] == []

    def test_clearing_selects_no_file(self, editor):
        # GIVEN
        _select(editor, 1)
        revealed = []
        editor.selectedComponentChanged.connect(revealed.append)

        # WHEN
        editor.clear()

        # THEN
        assert revealed == [None]
        assert (editor.selected_component, editor.jsonl_dimmed_component) == (None, None)

    def test_interact_mode_selects_nothing(self, editor):
        # GIVEN
        _select(editor, 1)

        # WHEN
        editor.setEditMode(False)
        editor.select([page_object(editor, 2)])

        # THEN
        assert editor.selected == []


class TestUndo(TestBase):
    def test_nothing_to_undo_at_first(self, editor):
        assert editor.undoAction["enabled"] is False
        assert editor.redoAction["enabled"] is False
        assert editor.undoAction["text"] == "Undo"

    def test_nudging_again_and_again_is_one_step(self, editor):
        # GIVEN
        _select(editor, 1)

        # WHEN
        for _ in range(3):
            editor.objects.nudge_selected(1, 0)

        # THEN
        assert page_object(editor, 1)["x"] == 13
        assert editor.undoAction["enabled"] is True
        assert editor.undoAction["text"] == "Undo Move p9b1"

        # WHEN
        editor.undo()

        # THEN
        assert page_object(editor, 1)["x"] == 10
        assert editor.session.is_dirty is False
        assert editor.undoAction["enabled"] is False
        assert editor.redoAction["text"] == "Redo Move p9b1"
        assert selected_ids(editor) == [1]

        # WHEN
        editor.redo()

        # THEN
        assert page_object(editor, 1)["x"] == 13
        assert editor.session.is_dirty is True

    def test_undoing_a_removal_brings_the_objects_back_selected(self, editor, dialogs):
        # GIVEN
        dialogs.answer = YES
        _select(editor, 1, 2)
        editor.objects.remove_selected()
        assert [obj for obj in editor.page_objects if obj.get("page") == 9] == []
        assert dialogs.titles == ["Remove objects"]
        assert editor.undoAction["text"] == "Undo Remove 2 objects"

        # WHEN
        editor.undo()

        # THEN
        assert sorted(selected_ids(editor)) == [1, 2]
        assert editor.session.is_dirty is False

    def test_removing_needs_a_yes(self, editor, dialogs):
        # GIVEN
        _select(editor, 1)

        # WHEN
        editor.objects.remove_selected()

        # THEN
        assert dialogs.titles == ["Remove object"]
        assert editor.session.is_dirty is False

    def test_undo_shows_the_page_of_the_change(self, editor):
        # GIVEN
        editor.set_page(1)
        other = page_object(editor, 50, page=1)
        editor.session.set_source_value(other, "text", "F")
        editor.set_page(9)

        # WHEN
        editor.undo()

        # THEN
        assert editor.current_index == 1
        assert page_object(editor, 50, page=1)["text"] == "E"

    def test_live_preview_follows_an_undo(self, editor, plate, async_loop):
        # GIVEN
        editor.plate.setLive(True)
        wait_until(lambda: plate.calls and plate.calls[-1] == ("set_page", 9))
        _select(editor, 1)
        editor.objects.nudge_selected(5, 0)
        editor.objects.nudge_selected(5, 0)
        wait_until(lambda: plate.calls[-1] == ("jsonl", {"page": 9, "id": 1, "x": 20}))
        plate.clear()

        # WHEN
        editor.undo()

        # THEN the move set y too, which the plate can't unset: it gets the page again
        wait_until(lambda: ("jsonl", {"page": 9, "id": 1, "obj": "label", "text": "A", "x": 10}) in plate.calls)
        assert plate.calls[0] == ("clear_page", 9)
        editor.plate.stop_live_preview()

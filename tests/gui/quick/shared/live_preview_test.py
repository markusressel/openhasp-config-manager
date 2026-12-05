"""
Live preview, Clear page and Restore plate of the `PlateLink` of an `EditorState`, without a window. Ported from
`tests/gui/page_layout_editor/live_preview_test.py`, plus the questions, which go through `Dialogs` now.
"""

import pytest

from openhasp_config_manager.gui.quick.shared.plate_link import KEEP, RESTORE
from openhasp_config_manager.gui.quick.window.dialogs import YES
from tests import TestBase
from tests.gui.helpers import qwait, wait_until
from tests.gui.page_layout_editor.helpers import _sent_objects
from tests.gui.quick.shared.helpers import component_key, page_object


@pytest.fixture(autouse=True)
def _loop(async_loop):
    """Sending to the plate runs in the asyncio thread."""


def _start(editor, plate):
    editor.plate.setLive(True)
    wait_until(lambda: plate.calls and plate.calls[-1] == ("set_page", 9) and not editor.busy.busy)


def _go_to(editor, plate, index: int):
    editor.go_to_page(index)
    wait_until(lambda: plate.calls and plate.calls[-1] == ("set_page", index))


def _label_50(editor):
    return next(obj for obj in editor.session.working_objects[component_key(editor, "editor.jsonl")] if obj.get("id") == 50)


class TestLivePreview(TestBase):
    def test_turning_it_on_sends_the_page_and_shows_it(self, editor, plate):
        # WHEN
        _start(editor, plate)

        # THEN
        calls = plate.calls
        assert calls[0] == ("clear_page", 9)
        assert {(9, 1), (9, 2)} <= set(_sent_objects(plate))
        assert calls[-1] == ("set_page", 9)
        assert editor.plate.live is True

    def test_an_edit_sends_only_the_changed_property(self, editor, plate):
        # GIVEN
        _start(editor, plate)
        plate.clear()

        # WHEN
        editor.session.set_source_value(page_object(editor, 1), "x", 20)

        # THEN
        wait_until(lambda: plate.calls)
        assert plate.calls == [("jsonl", {"page": 9, "id": 1, "x": 20})]

    def test_fast_edits_are_coalesced_and_the_last_one_is_sent(self, editor, plate):
        # GIVEN
        _start(editor, plate)
        plate.clear()
        label = page_object(editor, 1)

        # WHEN
        for x in range(20, 30):
            editor.session.set_source_value(label, "x", x)

        # THEN
        wait_until(lambda: plate.calls and plate.calls[-1] == ("jsonl", {"page": 9, "id": 1, "x": 29}))
        assert len(plate.calls) == 2

    def test_removing_an_object_deletes_it(self, editor, plate):
        # GIVEN
        _start(editor, plate)
        plate.clear()

        # WHEN
        editor.session.remove_object(page_object(editor, 2))

        # THEN
        wait_until(lambda: plate.calls)
        assert plate.calls == [("delete_object_id", 9, 2)]

    def test_a_page_that_was_sent_before_is_only_shown(self, editor, plate):
        # GIVEN
        _start(editor, plate)
        _go_to(editor, plate, 1)
        assert ("clear_page", 1) in plate.calls
        plate.clear()

        # WHEN
        _go_to(editor, plate, 9)

        # THEN
        assert plate.calls == [("set_page", 9)]

    def test_changes_of_a_page_that_is_not_shown_are_sent_when_it_is(self, editor, plate):
        # GIVEN
        _start(editor, plate)
        _go_to(editor, plate, 1)
        _go_to(editor, plate, 9)
        plate.clear()

        # WHEN
        editor.session.set_source_value(_label_50(editor), "x", 7)
        _go_to(editor, plate, 1)

        # THEN
        assert plate.calls == [("jsonl", {"page": 1, "id": 50, "x": 7}), ("set_page", 1)]

    def test_objects_removed_from_a_page_that_is_not_shown_are_deleted_when_it_is(self, editor, plate):
        # GIVEN
        _start(editor, plate)
        _go_to(editor, plate, 1)
        _go_to(editor, plate, 9)
        plate.clear()

        # WHEN
        editor.session.remove_object(_label_50(editor))
        _go_to(editor, plate, 1)

        # THEN
        assert plate.calls == [("delete_object_id", 1, 50), ("set_page", 1)]

    def test_a_page_the_editor_left_before_it_was_sent_is_not_sent(self, editor, plate, async_loop):
        # GIVEN: the plate is busy with something else, so the sends wait (in order) until the editor is back on page 9
        import asyncio

        lock = editor.plate._send_lock
        asyncio.run_coroutine_threadsafe(lock.acquire(), async_loop).result(timeout=5)
        editor.plate.setLive(True)

        # WHEN
        editor.go_to_page(1)
        editor.go_to_page(9)
        async_loop.call_soon_threadsafe(lock.release)

        # THEN: page 9 was sent once and shown twice, page 1 not at all
        wait_until(lambda: not editor.busy.busy)
        assert ("clear_page", 1) not in plate.calls
        assert plate.calls.count(("clear_page", 9)) == 1
        assert plate.calls.count(("set_page", 9)) == 2

    def test_forgotten_pages_are_sent_in_full_again(self, editor, plate):
        # GIVEN
        _start(editor, plate)
        _go_to(editor, plate, 1)
        plate.clear()

        # WHEN: e.g. the plate restarted
        editor.plate.forget_sent()
        _go_to(editor, plate, 9)

        # THEN
        assert plate.calls[0] == ("clear_page", 9)

    def test_clear_page_is_disabled_while_it_is_on(self, editor, plate):
        # GIVEN
        assert editor.plate.canClear is True

        # WHEN
        _start(editor, plate)

        # THEN
        assert editor.plate.canClear is False

    def test_stopping_silently_sends_nothing_more(self, editor, plate):
        # GIVEN
        _start(editor, plate)
        plate.clear()

        # WHEN
        editor.plate.stop_live_preview()
        editor.session.set_source_value(page_object(editor, 1), "x", 20)

        # THEN
        qwait(150)
        assert plate.calls == []
        assert editor.plate.live is False

    def test_turning_it_off_offers_to_restore_the_plate(self, editor, plate, dialogs):
        # GIVEN
        _start(editor, plate)
        plate.clear()
        dialogs.answers = [KEEP, RESTORE]

        # WHEN: kept
        editor.plate.setLive(False)

        # THEN
        assert dialogs.titles == ["Live preview off"]
        qwait(50)
        assert plate.calls == []

        # WHEN: restored
        _start(editor, plate)
        plate.clear()
        editor.plate.setLive(False)

        # THEN
        wait_until(lambda: plate.calls == [("restore_from_files",)])


class TestClearAndRestore(TestBase):
    def test_clear_page_asks_and_marks_the_page_out_of_sync(self, editor, plate, dialogs):
        # GIVEN
        out_of_sync = []
        editor.plate.pageOutOfSync.connect(out_of_sync.append)

        # WHEN: cancelled, then confirmed
        editor.plate.clearPage()
        dialogs.answer = YES
        editor.plate.clearPage()

        # THEN
        wait_until(lambda: out_of_sync == [9])
        assert plate.calls == [("clear_page", 9)]
        assert dialogs.titles == ["Clear page", "Clear page"]

    def test_restore_ends_live_preview_and_rebuilds_the_plate_from_its_files(self, editor, plate, dialogs):
        # GIVEN
        restored = []
        editor.plate.plateRestored.connect(lambda: restored.append(True))
        _start(editor, plate)
        plate.clear()
        dialogs.answer = YES

        # WHEN
        editor.plate.restorePlate()

        # THEN
        wait_until(lambda: restored)
        assert plate.calls == [("restore_from_files",)]
        assert editor.plate.live is False

    def test_a_failed_send_shows_an_error_that_retries(self, editor, plate, dialogs, monkeypatch):
        # GIVEN: the plate can't be reached
        from openhasp_config_manager.openhasp_client.openhasp import OpenHaspClient

        async def unreachable(client, *args):
            raise ConnectionError("unreachable")

        monkeypatch.setattr(OpenHaspClient, "restore_from_files", unreachable)
        dialogs.answer = YES

        # WHEN
        editor.plate.restorePlate()

        # THEN
        wait_until(lambda: editor.error["text"] != "")
        assert editor.error == {"text": "Restoring test_device from its files failed: unreachable", "canRetry": True}

        # WHEN
        editor.dismissError()

        # THEN
        assert editor.error == {"text": "", "canRetry": False}

    def test_clear_page_does_nothing_if_live_preview_was_turned_on_while_it_asked(self, editor, plate, dialogs):
        # GIVEN
        out_of_sync = []
        editor.plate.pageOutOfSync.connect(out_of_sync.append)
        dialogs.answer = YES
        dialogs.on_ask = lambda title: editor.plate.setLive(True) if title == "Clear page" else None

        # WHEN
        editor.plate.clearPage()

        # THEN: the page on the plate follows the draft, it is not cleared after it was sent
        wait_until(lambda: plate.calls and plate.calls[-1] == ("set_page", 9) and not editor.busy.busy)
        assert plate.calls.count(("clear_page", 9)) == 1
        assert out_of_sync == []

    def test_restore_plate_happens_if_the_draft_was_loaded_again_while_it_asked(self, editor, plate, dialogs):
        # GIVEN: the files of the device changed on disk meanwhile: a new `Device` of the same plate
        import copy

        def reload(_title):
            editor.pages_data.device = copy.copy(editor.pages_data.device)

        dialogs.answer = YES
        dialogs.on_ask = reload

        # WHEN
        editor.plate.restorePlate()

        # THEN
        wait_until(lambda: plate.calls == [("restore_from_files",)])

"""
Part tabs of `Tabs`, without a window: "Edit the part" opens a tab with one instance of a part of a device. Ported from
`tests/gui/part_tabs_test.py` (what isn't about the widgets or Save, which comes with `DraftActions`).
"""

from pathlib import Path

import pytest

from openhasp_config_manager.gui.domain.ui_session import TabSession
from openhasp_config_manager.gui.quick.window.dialogs import DISCARD
from tests import TestBase
from tests.gui.helpers import wait_until
from tests.gui.quick.shared.helpers import find_object, open_device
from tests.helpers import DEVICE_DIR, TEST_CFG_ROOT, TEST_DEVICE, copy_test_config

OTHER_DEVICE = "other_device"

# a shared part, two objects per instance
TILE_JSONL = (
    '{"page": 1, "id": "{{ id }}", "obj": "btn", "x": "{{ id * 4 }}", "y": 120, "w": 60, "h": 60, "text": "{{ id }}"}\n'
    '{"page": 1, "id": "{{ id + 1 }}", "obj": "label", "x": "{{ id * 4 }}", "y": 190, "text": "-"}\n'
)

PAGE_JSONL = (
    '{"page": 1, "id": 1, "obj": "label", "x": 10, "y": 10, "text": "Title"}\n'
    '{"!include": "common/parts/tile.jsonl", "for": {"id": [20, 30]}}\n'
)

# another file of the test device, outside of the part tabs
OTHER_JSONL = '{"page": 2, "id": 5, "obj": "label", "x": 10, "text": "Other"}\n'

OTHER_DEVICE_JSONL = '{"!include": "common/parts/tile.jsonl", "for": {"id": [40]}}\n'

# no page includes it
CARD_JSONL = '{"page": 3, "id": 7, "obj": "label", "x": 5, "text": "card"}\n'


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    return two_devices(tmp_path)


def two_devices(tmp_path: Path) -> Path:
    """The test device with a page that includes a shared part twice and another file, and another device."""
    config = (TEST_CFG_ROOT / DEVICE_DIR / "config.json").read_text()
    return copy_test_config(
        tmp_path,
        {
            "common/parts/tile.jsonl": TILE_JSONL,
            f"{DEVICE_DIR}/page.jsonl": PAGE_JSONL,
            f"{DEVICE_DIR}/other.jsonl": OTHER_JSONL,
            f"{DEVICE_DIR}/card.jsonl": CARD_JSONL,
            f"{DEVICE_DIR}/boot.cmd": "run L:/page.jsonl\nrun L:/other.jsonl\n",
            f"devices/{OTHER_DEVICE}/config.json": config,
            f"devices/{OTHER_DEVICE}/page.jsonl": OTHER_DEVICE_JSONL,
            f"devices/{OTHER_DEVICE}/boot.cmd": "run L:/page.jsonl\n",
        },
    )


@pytest.fixture
def tile(cfg_root) -> Path:
    return (cfg_root / "common" / "parts" / "tile.jsonl").resolve()


@pytest.fixture
def app(make_app, cfg_root):
    app = make_app(cfg_root)
    open_device(app, TEST_DEVICE)
    return app


def _shown(editor):
    return sorted(obj["id"] for obj in editor.page_objects if editor.is_shown(obj))


class TestPartTabs(TestBase):
    def test_edit_the_part_opens_a_part_tab_which_is_focused_when_asked_for_again(self, app, tile):
        # GIVEN
        tabs = app.tabs
        pages = tabs.active
        session = tabs.session
        first, second = session.part_instances(tile)

        # WHEN: "Edit the part" in the editor of the pages
        pages.editor.edit_part(tile)

        # THEN: a tab of its own, on the first instance, with only its objects shown
        tab = tabs.active
        assert tab.is_part and tabs.tabs == [pages, tab]
        assert tab.id == f"part:{TEST_DEVICE}:common/parts/tile.jsonl"
        assert tabs.title(tab) == "tile.jsonl · test_device"
        editor = tabs.editor
        assert editor is tab.editor is not pages.editor
        assert editor.session is session and editor.part_mode == first and editor.edit_mode
        assert _shown(editor) == [20, 21]
        assert pages.editor.part_mode is None and _shown(pages.editor) == [1, 20, 21, 30, 31]
        assert tabs.model.rows[1][1]["isPart"] is True

        # WHEN: from the pages again, for the other instance
        tabs.activate_tab(pages)
        tabs.edit_part(tile, second, session)

        # THEN: the same tab, on that instance
        assert tabs.active is tab and len(tabs.tabs) == 2
        assert editor.part_mode == second and _shown(editor) == [30, 31]

        # WHEN
        focus = tab.focus
        editor.partDone()

        # THEN
        assert tabs.tabs == [pages] and tabs.active is pages
        assert focus.instance is None

    def test_the_same_part_on_two_devices_and_an_edit_of_it_in_both(self, app, tile):
        # GIVEN: a part tab of each device
        tabs = app.tabs
        tabs.edit_part(tile)
        first = tabs.active
        open_device(app, OTHER_DEVICE)
        tabs.edit_part(tile)
        second = tabs.active

        # WHEN
        first.editor.editing.set_source_value(find_object(first.focus.session, 20), "text", "#{{ id }}")

        # THEN: the shared part changes in the other device too, and both tabs show unsaved changes
        assert [tab.title for tab in tabs.tabs] == [
            TEST_DEVICE,
            "tile.jsonl · test_device",
            OTHER_DEVICE,
            "tile.jsonl · other_device",
        ]
        assert find_object(second.focus.session, 40)["text"] == "#40"
        assert first.dirty and second.dirty
        assert tabs.title(second) == f"tile.jsonl · {OTHER_DEVICE} •"

    def test_undo_and_the_mark_of_unsaved_changes_are_about_the_part_and_its_file(self, app, tile):
        # GIVEN: an edit of the other file of the device, then one of the part in its tab
        tabs = app.tabs
        pages = tabs.active
        session = tabs.session
        session.set_source_value(find_object(session, 5), "x", 11)
        tabs.edit_part(tile)
        tab = tabs.active
        editor = tab.editor

        # THEN: the part tab has nothing to undo and no unsaved changes
        assert pages.dirty and not tab.dirty
        assert not editor.undoAction["enabled"]

        # WHEN
        editor.editing.set_source_value(find_object(session, 20), "y", 130)

        # THEN
        assert tab.dirty
        assert editor.undoAction["text"] == "Undo Change y of p1b20"

        # WHEN: undone in the part tab
        editor.undo()

        # THEN: only the edit of the part, the other file keeps its change
        assert find_object(session, 20)["y"] == 120 and find_object(session, 5)["x"] == 11
        assert not tab.dirty and not editor.undoAction["enabled"]
        assert pages.editor.undoAction["text"] == "Undo Change x of p2b5"

    def test_a_part_that_no_page_includes_is_a_part_tab_of_its_own(self, app, cfg_root):
        # GIVEN
        tabs = app.tabs
        pages = tabs.active
        card = (cfg_root / DEVICE_DIR / "card.jsonl").resolve()
        assert tabs.is_part_file(card) and not tabs.is_part_file(cfg_root / DEVICE_DIR / "page.jsonl")

        # WHEN
        tabs.edit_part(card)

        # THEN: the pages of the device stay in their tab
        tab = tabs.active
        assert tab.alone and tab is not pages
        assert [obj.get("id") for obj in tab.editor.page_objects] == [7]
        assert pages.editor.session is app.drafts.sessions[pages.session_key]
        assert tabs.session is tab.focus.session is not pages.editor.session

    def test_closing_a_changed_part_on_its_own_asks_and_survives_the_tab_closing_meanwhile(self, app, cfg_root):
        # GIVEN
        tabs = app.tabs
        tabs.edit_part((cfg_root / DEVICE_DIR / "card.jsonl").resolve())
        tab = tabs.active
        tab.editor.editing.set_source_value(tab.editor.page_objects[0], "x", 6)
        dialogs = app.asker

        # WHEN: cancelled
        assert tabs.close_tab(tab) is False

        # THEN
        assert dialogs.titles == ["Unsaved part"] and tab in tabs.tabs

        # WHEN: the device is closed while the question waits (it waits in an event loop), discarding the part
        def close_meanwhile(_title):
            dialogs.on_ask = None
            tabs.close_device(TEST_DEVICE)

        dialogs.on_ask = close_meanwhile
        dialogs.answer = DISCARD
        closed = tabs.close_tab(tab)

        # THEN
        assert closed is True
        assert dialogs.titles == ["Unsaved part"] * 3
        assert tabs.tabs == [] and tabs.active is None

    def test_closing_a_device_skips_a_tab_that_was_closed_while_a_question_waited(self, app, tile, cfg_root):
        # GIVEN: the pages, a changed part on its own, and a part tab of an instance
        tabs = app.tabs
        pages = tabs.active
        tabs.edit_part(tile)
        instance = tabs.active
        tabs.activate_tab(pages)
        tabs.edit_part((cfg_root / DEVICE_DIR / "card.jsonl").resolve())
        alone = tabs.active
        alone.editor.editing.set_source_value(alone.editor.page_objects[0], "x", 6)
        assert tabs.tabs == [pages, alone, instance]
        dialogs = app.asker

        # WHEN: the tab of the instance is closed while the question about the part on its own waits
        def close_meanwhile(_title):
            dialogs.on_ask = None
            assert tabs.close_tab(instance)

        dialogs.on_ask = close_meanwhile
        dialogs.answer = DISCARD
        tabs.close_device(TEST_DEVICE)

        # THEN
        assert dialogs.titles == ["Unsaved part"]
        assert tabs.tabs == [] and tabs.active is None
        assert app.plates.names == []

    def test_a_closed_tab_does_not_keep_its_plate_busy(self, app, tile):
        # GIVEN: a part tab that is sending to the plate
        tabs = app.tabs
        tabs.edit_part(tile)
        tab = tabs.active
        tab.editor.busy.enter()
        assert app.plates.get(TEST_DEVICE).status.sending

        # WHEN
        tabs.close_tab(tab)

        # THEN: the tab of the pages stays, and the plate is not busy for it
        assert tabs.tabs == [tabs.find(TEST_DEVICE)]
        assert not app.plates.get(TEST_DEVICE).status.sending

    def test_the_editor_of_a_closed_tab_is_deleted_only_after_it_is_done_sending(self, app, tile):
        from PyQt6 import sip
        from PyQt6.QtCore import QCoreApplication, QEvent

        # GIVEN: a part tab that is sending to the plate
        tabs = app.tabs
        tabs.edit_part(tile)
        editor = tabs.editor
        editor.busy.enter()

        # WHEN
        tabs.close_tab(tabs.active)
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

        # THEN: what sends can still call it back when it is done (`run_busy` leaves its `busy`)
        assert not sip.isdeleted(editor)
        editor.busy.leave()
        editor.set_error("Sending failed")
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert sip.isdeleted(editor)

    def test_a_revert_goes_on_in_the_instance_and_a_part_that_is_not_included_anymore_closes_its_tab(
        self, app, tile, cfg_root
    ):
        # GIVEN
        tabs = app.tabs
        session = tabs.session
        tabs.edit_part(tile, session.part_instances(tile)[1], session)
        tab = tabs.active
        tab.editor.editing.set_source_value(find_object(session, 30), "y", 130)

        # WHEN
        tabs.reload_draft()

        # THEN
        assert tab in tabs.tabs and tabs.session is not session
        assert tabs.session.describe_instance(tab.focus.instance) == "devices/test_device/page.jsonl:2 (id=30)"
        assert tab.editor.part_mode == tab.focus.instance and _shown(tab.editor) == [30, 31]
        assert find_object(tabs.session, 30)["y"] == 120

        # WHEN: the page doesn't include it anymore
        page = cfg_root / DEVICE_DIR / "page.jsonl"
        page.write_text(PAGE_JSONL.splitlines()[0] + "\n")
        tabs.reload_files({page})

        # THEN
        assert tab not in tabs.tabs
        assert [tab.title for tab in tabs.tabs] == [TEST_DEVICE]

    def test_a_page_built_again_says_the_selection_and_the_dimming_after_its_objects(self, app, tile):
        # GIVEN: an included object selected
        editor = app.tabs.editor
        editor.set_edit_mode(True)
        editor.select([find_object(editor.session, 20)])
        said = []
        editor.objectsChanged.connect(lambda how: said.append(how))
        for name in ("selectionChanged", "dimmingChanged", "selectedComponentChanged"):
            getattr(editor, name).connect(lambda *_, name=name: said.append(name))

        # WHEN: its include gets another loop: the objects of its instances are new, the page is built again
        editor.session.set_directive_value(find_object(editor.session, 20), "for", {"id": [40]})

        # THEN: what is said about the selection and the dimming comes after the objects of the new page
        assert "reload" in said and "dimmingChanged" in said and "selectionChanged" in said
        assert said.index("reload") < said.index("dimmingChanged") and said.index("reload") < said.index("selectionChanged")

    def test_after_a_revert_the_dimming_is_said_only_once_the_page_has_the_objects_of_the_new_draft(self, app, tile):
        # GIVEN: a part tab, and a listener like the preview, which asks about the objects of the page it built last
        tabs = app.tabs
        tabs.edit_part(tile, tabs.session.part_instances(tile)[1], tabs.session)
        editor = tabs.editor
        built = {"objects": list(editor.page_objects)}
        asked = []

        def on_objects(how):
            if how == "reload":
                built["objects"] = list(editor.page_objects)

        def on_dimming():
            try:
                asked.append([editor.is_dimmed(obj) for obj in built["objects"]])
            except KeyError as ex:
                asked.append(ex)

        editor.objectsChanged.connect(on_objects)
        editor.dimmingChanged.connect(on_dimming)

        # WHEN: the draft is loaded anew (the part tab goes on in the same instance)
        tabs.reload_draft()

        # THEN: no question about an object of the draft before (KeyError in `PlateSession._entry`)
        assert tabs.active.editor is editor and editor.part_mode is not None
        assert not [answer for answer in asked if isinstance(answer, KeyError)]
        assert asked[-1] == [obj["id"] not in (30, 31) for obj in editor.page_objects]

    def test_live_preview_of_the_device_sends_the_page_of_the_tab_that_was_active_last(self, app, tile, sent):
        # GIVEN: Live preview in the tab of the pages, on page 2
        tabs = app.tabs
        pages = tabs.active
        pages.editor.go_to_page(2)
        pages.editor.plate.setLive(True)
        wait_until(lambda: sent.calls(TEST_DEVICE)[-1:] == [("set_page", 2)])

        # WHEN
        tabs.edit_part(tile)
        tab = tabs.active

        # THEN: one Live preview for the device, which shows the page of the part
        assert tab.editor.plate is pages.editor.plate and tab.editor.plate.live
        wait_until(lambda: sent.calls(TEST_DEVICE)[-1:] == [("set_page", 1)])
        assert tabs.model.rows[1][1]["live"] is True

        # WHEN: an edit in the part tab
        tab.editor.editing.set_source_value(find_object(tabs.session, 20), "y", 130)

        # THEN
        wait_until(lambda: ("jsonl", {"page": 1, "id": 20, "y": 130}) in sent.calls(TEST_DEVICE))

        # WHEN
        tabs.close_tab(tab)

        # THEN: Live preview goes on with the page of the tab of the pages
        assert pages.editor.plate.live
        wait_until(lambda: sent.calls(TEST_DEVICE)[-1:] == [("set_page", 2)])
        pages.editor.plate.stop_live_preview()


class TestTabsOfTheLastSession(TestBase):
    def test_the_tabs_and_the_active_one_are_opened_again_without_live_preview(self, make_app, cfg_root, tile, settings):
        # GIVEN: the pages and a part tab on the second instance of the test device, the other device, and Live preview on
        first = make_app(cfg_root, settings=settings)
        open_device(first, TEST_DEVICE)
        session = first.tabs.session
        second = session.part_instances(tile)[1]
        first.tabs.edit_part(tile, second, session)
        description = session.describe_instance(second)
        open_device(first, OTHER_DEVICE)
        first.tabs.activate_tab(first.tabs.find_part(TEST_DEVICE, tile))
        first.plates.setLive(TEST_DEVICE, True)
        assert first.plates.is_live(TEST_DEVICE)

        # WHEN: the app starts again
        app = make_app(cfg_root, settings=settings)

        # THEN
        tabs = app.tabs
        assert [tab.title for tab in tabs.tabs] == [TEST_DEVICE, "tile.jsonl · test_device", OTHER_DEVICE]
        active = tabs.active
        assert active.is_part and active.focus.describe() == description
        assert tabs.editor.part_mode == active.focus.instance
        assert not any(app.plates.is_live(name) for name in app.plates.names)
        first.plates.link(TEST_DEVICE).stop_live_preview()

    def test_tabs_of_a_device_or_part_that_is_gone_are_skipped(self, make_app, settings, cfg_root, tile):
        from openhasp_config_manager.gui.qtcore.ui_session_store import UiSessionStore

        # GIVEN: the tabs of the last session, and the device and a part of two of them are gone
        store = UiSessionStore(cfg_root, settings)
        store.session.open_tabs = [
            TabSession("gone_device"),
            TabSession(TEST_DEVICE, "common/parts/gone.jsonl", "page.jsonl:2"),
            TabSession(OTHER_DEVICE),
            # an instance that isn't there anymore: the first one
            TabSession(TEST_DEVICE, "common/parts/tile.jsonl", "nope"),
            # a part that no page includes: on its own
            TabSession(TEST_DEVICE, f"{DEVICE_DIR}/card.jsonl"),
        ]
        store.session.active_tab = 1
        store.save()

        # WHEN
        app = make_app(cfg_root, settings=settings)

        # THEN
        tabs = app.tabs.tabs
        assert [tab.title for tab in tabs] == [
            OTHER_DEVICE,
            TEST_DEVICE,
            "tile.jsonl · test_device",
            "card.jsonl · test_device",
        ]
        tile_tab, card_tab = tabs[2:]
        assert tile_tab.is_part and tile_tab.focus.instance == app.drafts.sessions[tabs[1].session_key].part_instances(tile)[0]
        assert card_tab.is_part and card_tab.alone

        # THEN: what is open now is remembered
        assert [(tab.device, tab.part) for tab in app.ui_session.session.open_tabs] == [
            (OTHER_DEVICE, None),
            (TEST_DEVICE, None),
            (TEST_DEVICE, "common/parts/tile.jsonl"),
            (TEST_DEVICE, f"{DEVICE_DIR}/card.jsonl"),
        ]

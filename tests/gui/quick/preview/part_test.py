"""The preview of a part tab: only the objects of the instance (the page dimmed with "Show the page"), and a view per tab."""

from pathlib import Path

import pytest

from openhasp_config_manager.gui.domain.preview_zoom import fit_plate
from tests.helpers import DEVICE_DIR, copy_test_config

TILE_JSONL = (
    '{"page": 1, "id": "{{ id }}", "obj": "btn", "x": "{{ id * 4 }}", "y": 120, "w": 60, "h": 60, "text": "{{ id }}"}\n'
    '{"page": 1, "id": "{{ id + 1 }}", "obj": "label", "x": "{{ id * 4 }}", "y": 190, "text": "-"}\n'
)
PAGE_JSONL = (
    '{"page": 1, "id": 1, "obj": "label", "x": 10, "y": 10, "text": "Title"}\n'
    '{"!include": "common/parts/tile.jsonl", "for": {"id": [20, 30]}}\n'
)


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    return copy_test_config(
        tmp_path,
        {
            "common/parts/tile.jsonl": TILE_JSONL,
            f"{DEVICE_DIR}/page.jsonl": PAGE_JSONL,
            f"{DEVICE_DIR}/boot.cmd": "run L:/page.jsonl\n",
        },
    )


@pytest.fixture
def part_tab(ui, cfg_root):
    tabs = ui.app.tabs
    pages = tabs.active
    tabs.edit_part((cfg_root / "common" / "parts" / "tile.jsonl").resolve())
    ui.settle()
    return pages, tabs.active


def _shown(view):
    return sorted(item.obj_data.get("id") for item in view.host.editable_items() if item.isVisible())


def test_a_part_tab_shows_its_instance_and_the_page_dimmed_on_request(ui, part_tab):
    _, tab = part_tab
    view = ui.app.preview.view
    editor = tab.editor
    assert view.editor is editor

    # only the objects of the instance, fitted to them
    assert _shown(view) == [20, 21]
    assert view.zoom > fit_plate(480, 320, view._viewport).zoom and ui.shows("partModeBar_showPage")

    # "Show the page": all objects, the others dimmed
    editor.set_show_page(True)
    ui.settle()
    assert _shown(view) == [1, 20, 21, 30, 31]
    dimmed = sorted(item.obj_data.get("id") for item in view.host.editable_items() if item._dimmed)
    assert dimmed == [1, 30, 31]


def test_each_tab_keeps_its_zoom_and_a_closed_tab_its_view_goes(ui, part_tab):
    pages, tab = part_tab
    tabs, preview = ui.app.tabs, ui.app.preview
    part_view = preview.view
    part_view.set_zoom(3)

    tabs.activate(pages.id)
    ui.settle()
    assert preview.view is not part_view and preview.view.fits

    tabs.activate(tab.id)
    ui.settle()
    assert preview.view is part_view and part_view.zoom == 3

    tabs.close(tab.id)
    ui.settle()
    assert preview.view_of(tab.editor) is None and preview.view.editor is pages.editor


def test_a_revert_in_a_part_tab_shows_the_instance_of_the_new_draft(ui, part_tab):
    _, tab = part_tab
    view = ui.app.preview.view

    # WHEN: the draft is loaded anew (an exception of a slot would fail the test)
    ui.app.tabs.reload_draft()
    ui.settle()

    # THEN: the items are those of the new draft, only the instance shown
    assert view.editor is tab.editor and _shown(view) == [20, 21]
    assert all(any(item.obj_data is obj for obj in tab.editor.page_objects) for item in view.host.editable_items())


def test_a_drag_on_an_object_around_the_instance_says_why_and_selects_nothing(ui, part_tab):
    from tests.gui.quick.preview.view_test import _drag

    _, tab = part_tab
    editor, view = tab.editor, ui.app.preview.view
    editor.set_show_page(True)
    editor.set_edit_mode(True)
    ui.settle()
    reported = []
    editor.messageRequested.connect(lambda uid, text: reported.append(text))

    # WHEN: a drag from the title of the page (read-only here) over the objects of the instance
    _drag(view, (14, 14), (200, 250))

    # THEN: why it can't be moved, once, and no rubber band selected the objects of the instance
    assert len(reported) == 1 and editor.selected == []


def test_a_reinclude_with_a_selected_object_builds_the_page_before_the_dimming_is_asked(ui, part_tab):
    pages, _ = part_tab
    ui.app.tabs.activate(pages.id)
    ui.settle()
    editor, view = pages.editor, ui.app.preview.view
    editor.set_edit_mode(True)
    included = next(obj for obj in editor.page_objects if obj.get("id") == 20)
    editor.select([included])

    # WHEN: its include gets another loop, the objects of its instances go (the page is built again; an exception of a slot would fail the test)
    editor.session.set_directive_value(included, "for", {"id": [40]})
    ui.settle()

    # THEN: the view has the objects of the new page
    assert sorted(item.obj_data.get("id") for item in view.host.editable_items()) == [1, 40, 41]
    assert all(any(item.obj_data is obj for obj in editor.page_objects) for item in view.host.editable_items())

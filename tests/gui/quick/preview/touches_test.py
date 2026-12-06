"""
What touching the objects of the preview in Qt Quick changed (Interact mode) lives next to the draft: never in it, kept
over a page switch, forgotten by Edit mode and by Reset, which only Interact mode has. Ported from
`tests/gui/page_layout_editor/view_test.py` (`TestInteractMode`); touches with the mouse, the modes with the buttons.
"""

from tests.gui.quick.preview.helpers import middle, plate_point, same


def _touch(ui):
    """
    On page 2: a click on the slider (its `val` changes) and on the dropdown (its list opens).
    :return: the editor, the plate and the slider
    """
    editor = ui.app.tabs.editor
    editor.goToPage(2)
    ui.settle()
    assert not editor.edit_mode
    host = ui.app.preview.view.host
    slider = next(obj for obj in editor.page_objects if obj.get("obj") == "slider")
    dropdown = next(obj for obj in editor.page_objects if obj.get("obj") == "dropdown")
    for obj in (slider, dropdown):
        canvas = ui.item("plateCanvas")
        ui.click(canvas, at=canvas.mapFromScene(plate_point(ui, *middle(obj)).toPointF()))
    assert host.item_of(slider).data.get("val") != slider["val"] == 40
    assert host.runtime.open_dropdown == (2, dropdown["id"])
    return editor, host, slider


def test_touching_does_not_change_the_draft(ui):
    editor, _host, slider = _touch(ui)

    assert editor.session.source_of(slider)["val"] == 40 and slider["val"] == 40
    assert not editor.session.is_dirty and not editor.dirty


def test_going_to_another_page_keeps_what_was_touched(ui):
    editor, host, slider = _touch(ui)

    ui.click("previewButton_page.previous")
    assert editor.page != 2
    ui.click("previewButton_page.next")

    assert editor.page == 2
    assert not host.runtime.is_empty
    assert host.item_of(same(editor, slider)).data.get("val") != 40


def test_edit_mode_shows_the_draft_and_forgets_the_touches(ui):
    editor, host, slider = _touch(ui)

    ui.click("previewButton_edit_mode")

    assert editor.edit_mode and host.runtime.is_empty
    assert host.item_of(same(editor, slider)).data.get("val") == 40


def test_reset_forgets_the_touches_and_is_only_there_in_interact_mode(ui):
    _editor, host, _slider = _touch(ui)
    assert ui.shows("previewButton_reset_interactions")

    ui.click("previewButton_reset_interactions")
    assert host.runtime.is_empty

    ui.click("previewButton_edit_mode")
    assert not ui.shows("previewButton_reset_interactions")
    ui.click("previewButton_edit_mode")
    assert ui.shows("previewButton_reset_interactions")


def test_a_new_value_of_the_draft_wins_over_the_touched_one(ui):
    editor, host, slider = _touch(ui)

    editor.session.set_source_value(slider, "val", 10)
    ui.settle()

    assert host.runtime.get((2, slider["id"]), "val", same(editor, slider)) == 10
    assert host.item_of(same(editor, slider)).data.get("val") == 10

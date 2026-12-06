"""
The rendered view of the Code view in the window: it follows the current tab (empty, with a placeholder, for a file
without objects in the draft), and is up to date again once the text is saved and the draft loaded from it. The ports of
`TestOpening::test_the_rendered_view_follows_the_current_tab` and `test_the_rendered_view_says_when_it_is_out_of_date`
of `tests/gui/source_editor_window_test.py`.
"""

from PyQt6.QtCore import Qt

from tests.gui.quick.code.conftest import PAGE
from tests.gui.quick.shared.helpers import find_object

CTRL = Qt.KeyboardModifier.ControlModifier


def _open(ui, path):
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("split")
    assert ui.app.code.open_file(path, 1)
    ui.settle()
    return ui.app.code.editor_of(path)


def test_the_rendered_view_follows_the_current_tab(ui, page, cfg_root):
    # GIVEN: the objects of the page
    _open(ui, page)
    assert '"text":"Hello"' in ui.item("renderedText").property("text")
    assert not ui.shows("renderedPlaceholder")
    other = cfg_root / "other.cmd"
    other.write_text("page 1\n")

    # WHEN: a file without objects in the draft
    _open(ui, other)

    # THEN: nothing rendered, and the placeholder says why
    assert ui.item("renderedText").property("text") == ""
    assert ui.shows("renderedPlaceholder")
    assert ui.text("renderedPlaceholder") == "No objects of this file in the draft."

    # WHEN: back to the tab of the page
    ui.click("fileTab_editor.jsonl")

    # THEN
    assert '"text":"Hello"' in ui.item("renderedText").property("text")
    assert not ui.shows("renderedPlaceholder")


def test_the_rendered_view_is_up_to_date_again_after_saving(ui, page):
    # GIVEN: unsaved text
    editor = _open(ui, page)
    assert not ui.shows("renderedOutOfDate")
    editor.go_to(2, PAGE.split("\n")[1].index('"x": 10') + len('"x": 1'))
    ui.focus("textEdit")
    ui.type("5")
    assert '"x": 150' in editor.text
    assert ui.shows("renderedOutOfDate")

    # WHEN: saved
    ui.key(Qt.Key.Key_S, CTRL)

    # THEN: once the draft is loaded from the saved file
    ui.wait_until(lambda: not ui.app.code.rendered["outOfDate"])
    ui.wait_until(lambda: not ui.shows("renderedOutOfDate"))
    assert find_object(ui.app.tabs.session, 1)["x"] == 150
    assert '"x":150' in ui.item("renderedText").property("text")

"""
Opening files in the Code view of the window and going back and forth between them: a double click in the Files tree
opens a file next to the rendered view, the back and forward buttons of the mouse do nothing without a jump to go back
to, and the tabs the app opens by itself (a preview, the tabs of the last session) are no jumps. The ports of
`TestNavigationHistory` and `TestOpening::test_double_click_in_the_tree_opens_the_file_next_to_the_rendered_view` of
`tests/gui/source_editor_window_test.py`.
"""

from PyQt6.QtCore import Qt

from tests.gui.quick.code.conftest import PAGE
from tests.gui.quick.ui import MOUSE
from tests.helpers import DEVICE_DIR

BACK = Qt.MouseButton.BackButton
FORWARD = Qt.MouseButton.ForwardButton


def _shown_text(ui):
    """The text of the tab that shows (each open tab has one)."""
    return next(item for item in ui.items("textEdit") if item.isVisible())


def _double_click(ui, name: str):
    ui.grab()
    item = ui.item(name)
    ui.wait_reachable(item)
    MOUSE.mouseDClick(ui.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, ui.center(item))
    ui.settle()


def test_a_double_click_in_the_files_tree_opens_the_file_next_to_the_rendered_view(ui, page):
    # GIVEN: the Code view shows only what is rendered
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.toolWindows.open("files_dock")
    ui.app.code.setMode("rendered")
    ui.settle()

    # WHEN
    _double_click(ui, "fileRow_editor.jsonl")

    # THEN: its text, next to the rendered view
    assert ui.app.code.current_file == page.resolve()
    assert ui.app.code.mode == "split"
    assert ui.shows("sourcePane") and ui.shows("renderedPane")
    assert _shown_text(ui).property("text") == PAGE


def test_nothing_happens_without_history(ui, page):
    # GIVEN: a file opened, no jump made
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("source")
    ui.app.code.open_file(page, 2)
    ui.settle()

    # WHEN: back and forward
    ui.click(_shown_text(ui), button=BACK)
    ui.click(_shown_text(ui), button=FORWARD)

    # THEN: still there
    assert ui.app.code.current_file == page.resolve()
    assert ui.app.code.open_files() == [page.resolve()]
    assert ui.app.code.location.line == 2


def test_previews_and_restored_tabs_are_no_jumps(ui, page, cfg_root):
    boot = (cfg_root / DEVICE_DIR / "boot.cmd").resolve()
    code = ui.app.code
    ui.app.toolWindows.open("jsonl_dock")
    code.setMode("source")
    code.open_file(boot, 1)
    ui.settle()

    # WHEN: a preview (an object selected in the preview shows its line), and a tab the app opens without the focus (the
    # tabs of the last session)
    code.open_file(page, 2, preview=True)
    code.open_file(boot, focus=False)
    code.current_editor.go_to(2)
    ui.settle()

    # THEN: back has nowhere to go (not to the page, not to the first line of boot.cmd)
    ui.click(_shown_text(ui), button=BACK)
    assert code.current_file == boot
    assert code.location.line == 2

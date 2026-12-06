"""Keyboard first: Tab goes through the whole window in reading order, and what it reaches works with keys."""

from PyQt6.QtCore import Qt

from tests.helpers import TEST_DEVICE


def _tab_through(ui, count: int) -> list[str]:
    """The names of the items Tab gives the focus to, `count` times."""
    names = []
    for _ in range(count):
        ui.key(Qt.Key.Key_Tab)
        item = ui.window.activeFocusItem()
        names.append(item.objectName() if item is not None else "")
    return names


def test_tab_goes_through_the_rails_and_views_in_reading_order(ui):
    names = _tab_through(ui, 60)

    order = [
        "railButton_devices_dock",
        f"device_{TEST_DEVICE}",
        f"deviceLive_{TEST_DEVICE}",
        "fileTree",
        f"tab_dev:{TEST_DEVICE}",
        "plateCanvas",
        "pageIndicator",
        "railButton_properties_dock",
        "railButton_logs_dock",
    ]
    # each is reached, in this order (the left rail, the left views, the center, the right rail, the bottom rail)
    first = [names.index(name) for name in order]
    assert first == sorted(first)
    # and Tab comes round to the start again
    assert names.count("railButton_devices_dock") >= 2


def test_the_page_segments_go_through_the_pages_with_the_arrows(ui):
    editor = ui.app.tabs.editor
    ui.item("pageIndicator").forceActiveFocus()
    start = editor.page

    ui.key(Qt.Key.Key_Right)
    assert editor.page != start
    ui.key(Qt.Key.Key_Left)
    assert editor.page == start
    ui.key(Qt.Key.Key_End)
    assert editor.page == editor.pageChoices[-1]["page"]
    ui.key(Qt.Key.Key_Home)
    assert editor.page == editor.pageChoices[0]["page"]
    assert ui.item("pageSegmentFocus").isVisible()

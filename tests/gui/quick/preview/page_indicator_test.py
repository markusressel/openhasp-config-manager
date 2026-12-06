"""
Going through the pages in the preview in Qt Quick, with the mouse: the segments under the page bar (`PageSegments`), the
page choice and the arrows of the bar, and the buttons of a page whose `action` changes the page. Ported from
`tests/gui/page_layout_editor/view_test.py` (`TestPageIndicator`, `TestPageSelection`, `TestNavigationButtons`).
"""

from pathlib import Path

import pytest
from PyQt6.QtCore import QPointF, Qt

from tests.gui.quick.support.editor_files import EDITOR_JSONL
from tests.gui.quick.preview.helpers import plate_point
from tests.helpers import DEVICE_DIR, copy_test_config

PREV_BUTTON = (
    '{"page": 9, "id": 50, "obj": "btn", "text": "prev", "x": 300, "y": 200, "w": 80, "h": 40, "action": "prev"}\n'
)
NEXT_BUTTON = '{"page": 9, "id": 51, "obj": "btn", "text": "next", "x": 300, "y": 100, "w": 80, "h": 40, "action": "next"}\n'
NEXT_SETTING = '{"page": 9, "id": 0, "next": 4}\n'


@pytest.fixture
def editor_jsonl() -> str:
    return EDITOR_JSONL


@pytest.fixture
def cfg_root(tmp_path, editor_jsonl) -> Path:
    """A copy of the test config whose device loads its home page and `editor.jsonl` (pages 1 and 9)."""
    return copy_test_config(
        tmp_path,
        {
            f"{DEVICE_DIR}/editor.jsonl": editor_jsonl,
            f"{DEVICE_DIR}/boot.cmd": "run L:/home_page.jsonl\nrun L:/editor.jsonl\n",
        },
    )


def _segment_color(ui, page: int) -> str:
    """The color of the segment of a page (the Rectangle that is drawn, not the ring of the focus)."""
    cell = ui.item(f"pageSegment_{page}")
    [segment] = [item for item in cell.childItems() if item.objectName() == "" and item.inherits("QQuickRectangle")]
    color = segment.property("color")
    return color.name() if color.alpha() else "transparent"


class TestPageIndicator:
    def test_it_has_a_segment_per_page_and_shows_the_current_one(self, ui):
        editor = ui.app.tabs.editor
        editor.goToPage(5)
        ui.settle()

        # THEN: a segment per page (also the empty ones and the global page 0)
        assert [choice["page"] for choice in editor.pageChoices] == list(range(0, 13))
        assert all(ui.shows(f"pageSegment_{page}") for page in range(0, 13))
        assert [choice["page"] for choice in editor.pageChoices if choice["count"]] == [1, 9]
        # the current one stands out, a page with objects is brighter than an empty one
        current, full, empty = _segment_color(ui, 5), _segment_color(ui, 9), _segment_color(ui, 2)
        assert len({current, full, empty}) == 3
        assert _segment_color(ui, 3) == empty
        # page 0 is an outline
        assert _segment_color(ui, 0) == "transparent"

        # WHEN: another page
        ui.click("pageSegment_9")

        # THEN
        assert editor.page == 9
        assert _segment_color(ui, 9) == current and _segment_color(ui, 5) == empty

    def test_a_click_on_a_segment_or_the_gap_after_it_goes_to_its_page(self, ui):
        editor = ui.app.tabs.editor
        editor.goToPage(5)
        ui.settle()
        segment = ui.item("pageSegment_3")
        next_segment = ui.item("pageSegment_4")
        gap = (next_segment.x() - (segment.x() + segment.width())) / 2

        # WHEN: on the segment
        ui.click(segment, at=QPointF(2, segment.height() / 2))
        # THEN
        assert editor.page == 3

        # WHEN: in the gap after it
        editor.goToPage(5)
        ui.settle()
        assert gap > 0
        ui.click(segment, at=QPointF(segment.width() + gap, segment.height() / 2))
        # THEN: every click on the bar hits a page
        assert editor.page == 3


class TestPageSelection:
    def test_every_page_and_the_global_page_can_be_chosen(self, ui):
        editor = ui.app.tabs.editor
        editor.goToPage(9)
        ui.settle()

        # THEN: also pages without objects
        assert [choice["page"] for choice in editor.pageChoices] == list(range(0, 13))
        assert editor.pageChoices[0]["label"] == "Global (page 0)"
        assert editor.pageChoices[7]["label"] == "Page 7"
        assert ui.item("previewPageChoice").property("displayText") == "Page 9"

        # WHEN: the global page is chosen in the list of pages
        ui.focus("previewPageChoice")
        ui.key(Qt.Key.Key_Home)

        # THEN: only what is on all pages
        assert editor.page == 0
        assert ui.item("previewPageChoice").property("displayText") == "Global (page 0)"
        assert all(obj.get("page") == 0 for obj in editor.page_objects)

    def test_the_arrows_go_through_the_pages_of_the_choice(self, ui):
        editor = ui.app.tabs.editor
        editor.goToPage(11)
        ui.settle()
        visited = []

        for _ in range(3):
            ui.click("previewButton_page.next")
            visited.append(editor.page)
        assert visited == [12, 0, 1]

        ui.click("previewButton_page.previous")
        assert editor.page == 0
        ui.click("previewButton_page.previous")
        assert editor.page == 12


class TestButtonsOfThePage:
    @pytest.fixture
    def editor_jsonl(self) -> str:
        return EDITOR_JSONL + PREV_BUTTON + NEXT_BUTTON + NEXT_SETTING

    def test_a_click_on_prev_changes_the_page_after_the_click_is_handled(self, ui):
        # GIVEN: Interact mode
        editor = ui.app.tabs.editor
        editor.goToPage(9)
        ui.settle()
        assert not editor.edit_mode

        # WHEN
        ui.click("plateCanvas", at=ui.item("plateCanvas").mapFromScene(QPointF(plate_point(ui, 340, 220))))

        # THEN: the page changed; the button outlived the click that rebuilt the page (it crashed the widget window)
        ui.wait_until(lambda: editor.page != 9)
        ui.settle()
        assert ui.shows("plateCanvas")

    def test_the_buttons_follow_the_settings_of_the_page_and_the_bar_does_not(self, ui):
        # GIVEN: the buttons of page 9 lead to 4, not to the page the bar goes to
        editor = ui.app.tabs.editor
        editor.goToPage(9)
        ui.settle()

        # WHEN: a touch on a button with the action next
        ui.click("plateCanvas", at=ui.item("plateCanvas").mapFromScene(QPointF(plate_point(ui, 340, 120))))

        # THEN
        ui.wait_until(lambda: editor.page == 4)

        # WHEN: the bar ignores the settings
        editor.goToPage(9)
        ui.settle()
        ui.click("previewButton_page.next")

        # THEN
        assert editor.page == 10


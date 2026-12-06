"""
Ctrl+click in the Code view of the window, on what the analysis of the device knows: the key of a variable file opens
where it is used (says so if nowhere, lists several places to choose from), a variable of a template opens where it is
defined, and the back button of the mouse returns from such a jump. The ports of `TestUsagesOfVariables`,
`TestUsagesPopup`, `TestNavigationHistory::test_back_and_forward_buttons_follow_the_jumps` and
`TestOpening::test_ctrl_click_on_a_variable_opens_its_definition` of `tests/gui/source_editor_window_test.py`.
"""

from pathlib import Path

import pytest
from PyQt6.QtCore import QPointF, Qt

from openhasp_config_manager.gui.domain.variables.usages import Usage
from tests.gui.quick.code.conftest import PAGE
from tests.gui.quick.ui import MOUSE
from tests.helpers import DEVICE_DIR, copy_test_config, write_page

CTRL = Qt.KeyboardModifier.ControlModifier

VARIABLES = "shared: 1\nsingle: 2\nnobody: 3\nheader:\n  bar:\n    height: 27\n"

# `shared` is used twice, `single` once (line 4), `nobody` nowhere, `header.bar.height` once (line 6)
EDITOR = (
    PAGE
    + '{"page": 1, "id": 9, "obj": "label", "text": "{{ shared }} {{ single }}"}\n'
    + '{"page": 1, "id": 10, "obj": "label", "text": "{{ shared }}"}\n'
    + '{"page": 1, "id": 11, "obj": "label", "y": "{{ header.bar.height }}"}\n'
)


@pytest.fixture
def cfg_root(tmp_path) -> Path:
    # written before the window loads the device
    root = copy_test_config(tmp_path, {f"{DEVICE_DIR}/vars.yaml": VARIABLES})
    write_page(root, EDITOR)
    return root


@pytest.fixture
def variables(cfg_root) -> Path:
    return (cfg_root / DEVICE_DIR / "vars.yaml").resolve()


@pytest.fixture
def page(cfg_root) -> Path:
    return (cfg_root / DEVICE_DIR / "editor.jsonl").resolve()


def _open(ui, path: Path, line: int = 1):
    ui.app.toolWindows.open("jsonl_dock")
    ui.app.code.setMode("source")
    assert ui.app.code.open_file(path, line)
    ui.settle()
    return ui.app.code.editor_of(path)


def _shown_text(ui):
    """The text of the tab that shows (each open tab has one)."""
    return next(item for item in ui.items("textEdit") if item.isVisible())


def _point(ui, editor, needle: str, offset: int = 2):
    """:return: the point of the window in the middle of the character `offset` into the first `needle` of the text"""
    position = editor.text.index(needle) + offset
    rect, after = editor.view.rectangle(position), editor.view.rectangle(position + 1)
    return _shown_text(ui).mapToScene(QPointF((rect.left() + after.left()) / 2, rect.center().y())).toPoint()


def _ctrl_click(ui, editor, needle: str, offset: int = 2):
    ui.grab()
    MOUSE.mouseClick(ui.window, Qt.MouseButton.LeftButton, CTRL, _point(ui, editor, needle, offset))
    ui.settle()


class TestUsagesOfAKey:
    def test_a_key_without_usages_says_so(self, ui, variables):
        editor = _open(ui, variables)

        _ctrl_click(ui, editor, "nobody")

        assert ui.text("codeStatus") == "nobody is not used"
        assert ui.app.code.current_file == variables
        assert not ui.app.code.usages["shown"]

    def test_a_single_usage_is_opened_and_back_returns_from_it(self, ui, variables, page):
        # GIVEN: the cursor in vars.yaml
        editor = _open(ui, variables, 2)

        # WHEN: Ctrl+click on the key of `single`, which one line uses
        _ctrl_click(ui, editor, "single")

        # THEN: that line
        assert ui.app.code.current_file == page
        assert ui.app.code.current_editor.cursor_line_column[0] == 4
        assert _shown_text(ui).property("text") == EDITOR

        # WHEN: the back button of the mouse
        ui.click(_shown_text(ui), button=Qt.MouseButton.BackButton)

        # THEN: the place the jump came from
        assert ui.app.code.current_file == variables
        assert ui.app.code.location.line == 2

        # WHEN: forward
        ui.click(_shown_text(ui), button=Qt.MouseButton.ForwardButton)

        # THEN
        assert ui.app.code.current_file == page
        assert ui.app.code.location.line == 4

    def test_several_usages_are_listed_and_one_is_chosen_by_activating_it(self, ui, variables, page):
        editor = _open(ui, variables)
        lines = EDITOR.split("\n")

        # WHEN
        _ctrl_click(ui, editor, "shared")

        # THEN: grouped by their file, the first one current, its code around it in the preview
        ui.wait_until(lambda: ui.shows("usagesPopover"))
        rows = ui.app.code.usages["items"]
        assert [row["text"] for row in rows if row["header"]] == [f"{DEVICE_DIR}/editor.jsonl  (2)"]
        assert len(ui.items("usage_0")) == 1 and len(ui.items("usage_1")) == 1
        preview = ui.item("usagePreviewText")
        assert preview.property("text") == rows[1]["preview"]

        # WHEN: the second one is selected
        ui.key(Qt.Key.Key_Down)

        # THEN: its code shows, nothing is opened yet
        assert ui.item("usagesList").property("currentIndex") == 2
        assert preview.property("text") == rows[2]["preview"] and rows[2]["preview"] != rows[1]["preview"]
        assert "{{ shared }}" in rows[2]["preview"] and lines[4].count("shared") == 1
        assert ui.app.code.usages["shown"] and ui.app.code.current_file == variables

        # WHEN: activated
        ui.key(Qt.Key.Key_Return)

        # THEN
        assert not ui.app.code.usages["shown"]
        assert ui.app.code.current_file == page
        assert ui.app.code.current_editor.cursor_line_column[0] == 5

    def test_many_usages_do_not_make_the_card_bigger_than_the_window(self, ui, variables, page):
        editor = _open(ui, variables)
        ui.app.code.usages_of = lambda path, name: [Usage(page, 1, 0, 1) for _ in range(300)]

        _ctrl_click(ui, editor, "shared")

        ui.wait_until(lambda: ui.shows("usagesPopover"))
        card, usages = ui.item("usagesPopover"), ui.item("usagesList")
        assert card.height() <= ui.window.height()
        assert usages.property("contentHeight") > usages.height()

    def test_a_click_on_a_file_folds_its_usages(self, ui, variables, page, cfg_root):
        other = (cfg_root / DEVICE_DIR / "other.jsonl").resolve()
        other.write_text('{"page": 1, "id": 0}\n')
        editor = _open(ui, variables)
        ui.app.code.usages_of = lambda path, name: [Usage(page, 1, 0, 1), Usage(page, 2, 0, 1), Usage(other, 1, 0, 1)]
        _ctrl_click(ui, editor, "shared")
        ui.wait_until(lambda: ui.shows("usagesPopover"))

        def headers():
            return [(row["header"], row.get("folded")) for row in ui.app.code.usages["items"]]

        assert headers() == [(True, False), (False, None), (False, None), (True, False), (False, None)]

        # WHEN: a click on the first file
        ui.click("usageFile_0")

        # THEN: its usages are hidden, the other file's stay
        assert headers() == [(True, True), (True, False), (False, None)]
        assert len(ui.items("usage_0")) == 0 and len(ui.items("usage_2")) == 1

        # WHEN: again
        ui.click("usageFile_0")

        # THEN
        assert len(headers()) == 5 and len(ui.items("usage_0")) == 1


class TestKeysOfAVariableFile:
    def test_a_key_is_ctrl_clickable_in_a_variable_file(self, ui, variables):
        editor = _open(ui, variables)
        asked = []
        editor.usagesRequested.connect(lambda name, x, y: asked.append(name))

        # (a key without usages: the click doesn't open another file)
        _ctrl_click(ui, editor, "nobody", 3)
        _ctrl_click(ui, editor, "height")

        assert asked == ["nobody", "header.bar.height"]


class TestDefinitions:
    def test_ctrl_click_on_a_variable_opens_its_definition(self, ui, variables, page):
        editor = _open(ui, page)

        # WHEN: on the part `bar` of `header.bar.height`
        _ctrl_click(ui, editor, "bar.height", 1)

        # THEN: where `header.bar` is defined
        assert ui.app.code.current_file == variables
        assert ui.app.code.current_editor.cursor_line_column[0] == 5
        assert _shown_text(ui).property("text") == VARIABLES

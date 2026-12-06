"""Ctrl+click on references and the card of the hover of the Code view's `FileEditor` (no window)."""

from pathlib import Path

from openhasp_config_manager.gui.domain.problems import Severity
from openhasp_config_manager.gui.domain.source.issues import SourceIssue
from openhasp_config_manager.gui.domain.source.syntax import Language
from openhasp_config_manager.gui.domain.variables.definitions import Definition
from tests.gui.quick.code.helpers import make_editor
from tests.gui.helpers import wait_until


def _point(typist, position: int):
    """:return: the middle of the character at a position of the file (no folds), in the coordinates of the text"""
    rect = typist.view.rectangle(position)
    after = typist.view.rectangle(position + 1)
    return (rect.left() + after.left()) / 2, rect.center().y()


def _at(typist, prefix: str):
    return _point(typist, len(prefix))


class TestLinks:
    def test_ctrl_click_on_a_reference(self, qapp):
        typist = make_editor("run L:/pages.jsonl\nrun x", language=Language.CMD)
        targets = []
        typist.editor.linkRequested.connect(targets.append)

        assert typist.editor.ctrlClicked(*_at(typist, "run L:/pa"))
        assert not typist.editor.ctrlClicked(*_at(typist, "run L:/pages.jsonl\nru"))

        assert targets == ["pages.jsonl"]

    def test_ctrl_click_on_a_part_of_a_variable(self, qapp):
        typist = make_editor('{"h": "{{ common.header.height }}"}')
        known = {"common", "common.header"}
        typist.editor.set_definition_finder(lambda name: Definition(Path("x.yaml"), 1, 0) if name in known else None)
        names = []
        typist.editor.definitionRequested.connect(names.append)

        for prefix in ('{"h": "{{ com', '{"h": "{{ common.hea', '{"h": "{{ common.header.hei'):
            typist.editor.ctrlClicked(*_at(typist, prefix))

        assert names == ["common", "common.header"]

    def test_hovering_with_ctrl_underlines_the_reference(self, qapp):
        typist = make_editor("run L:/pages.jsonl", language=Language.CMD)
        typist.editor.mouseMoved(*_at(typist, "run L:/pa"), True)
        assert typist.editor.overLink
        assert [m for m in typist.editor.marks if m["kind"] == "link"]
        typist.editor.controlReleased()
        assert not typist.editor.overLink
        assert not [m for m in typist.editor.marks if m["kind"] == "link"]

    def test_ctrl_click_on_the_path_of_an_include(self, qapp):
        typist = make_editor('{"!include": "common/parts/button.jsonl"}')
        paths = []
        typist.editor.includeRequested.connect(paths.append)
        typist.editor.ctrlClicked(*_at(typist, '{"!include": "common/pa'))
        assert paths == ["common/parts/button.jsonl"]

    def test_ctrl_click_on_a_key_of_a_variable_file_asks_for_its_usages(self, qapp):
        typist = make_editor("header:\n  height: 44\n", path=Path("/cfg/common/vars.yaml"))
        asked = []
        typist.editor.usagesRequested.connect(lambda name, x, y: asked.append(name))
        typist.editor.ctrlClicked(*_at(typist, "header:\n  hei"))
        assert asked == ["header.height"]


class TestHover:
    def test_card_content_of_a_property(self, qapp):
        typist = make_editor('{"w": "33%", "nope": 1, "bg_color02": "x"}')

        def at(prefix: str):
            return typist.editor.card_content_at(len(prefix))

        assert at('{"').help.name == "w" and "pixels" in at('{"').help.summary
        assert at('{"w": "33%", "no').is_empty()
        assert at('{"w": "33%').is_empty()

    def test_card_content_of_a_variable_is_its_value(self, qapp):
        typist = make_editor('{"h": "{{ header.height }}"}')
        typist.editor.set_value_source(lambda name: 44 if name == "header.height" else {"height": 44}, lambda text: "44")
        found = typist.editor.card_content_at(len('{"h": "{{ header.he')).help
        assert (found.name, found.summary) == ("header.height", "`44`")

    def test_the_card_shows_after_a_short_delay_above_the_property_with_the_issues(self, qapp):
        typist = make_editor('{"w": "33%"}')
        typist.editor.set_app_markers([SourceIssue(1, 1, 3, Severity.ERROR, "Broken")])

        typist.editor.mouseMoved(*_at(typist, '{"'), False)
        assert not typist.editor.hover["shown"]
        wait_until(lambda: typist.editor.hover["shown"], 1000)

        hover = typist.editor.hover
        assert hover["help"]["name"] == "w"
        assert hover["issues"] == [{"severity": "error", "text": "Broken"}]
        # about the word `w`
        assert hover["x"] == round(typist.view.rectangle(2).left())

    def test_the_card_stays_while_the_mouse_is_on_it_and_goes_after_it_left(self, qapp):
        typist = make_editor('{"w": "33%"}')
        typist.editor.mouseMoved(*_at(typist, '{"'), False)
        wait_until(lambda: typist.editor.hover["shown"], 1000)

        typist.editor.mouseLeft()
        typist.editor.cardEntered()
        assert not typist.editor.grace_timer.isActive()
        typist.editor.cardLeft()
        wait_until(lambda: not typist.editor.hover["shown"], 1000)

    def test_the_card_goes_away_when_typing_or_clicking(self, qapp):
        typist = make_editor('{"w": "33%"}')
        for action in (lambda: typist.type("x"), typist.editor.mousePressed):
            typist.editor.mouseMoved(*_at(typist, '{"'), False)
            wait_until(lambda: typist.editor.hover["shown"], 1000)
            action()
            assert not typist.editor.hover["shown"]

    def test_values_are_shown_after_the_line_when_asked_for(self, qapp):
        typist = make_editor('{"h": "{{ header.height }}"}\n{"x": 1}')
        typist.editor.set_value_source(lambda name: 44, lambda text: "44")
        typist.editor.set_show_values(True)
        values = [m for m in typist.editor.marks if m["kind"] == "values"]
        assert [m["text"] for m in values] == ["= 44"]

    def test_unused_variables_are_dimmed_and_explained(self, qapp):
        typist = make_editor("a: 1\nb: 2\n", path=Path("/cfg/common/vars.yaml"))
        typist.editor.set_hints([SourceIssue(2, 0, 1, Severity.WARNING, "b is not used")])
        assert typist.editor.hints_at(2) and not typist.editor.hints_at(1)
        assert typist.editor.card_content_at(len("a: 1\n")).issues == [(Severity.WARNING, "b is not used")]

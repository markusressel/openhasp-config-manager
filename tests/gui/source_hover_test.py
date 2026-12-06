"""What the card of the text editor shows (`gui/domain/source/hover.py`), Qt-free."""

from openhasp_config_manager.gui.domain.problems import Severity
from openhasp_config_manager.gui.domain.source.hover import card_content, word_at
from openhasp_config_manager.gui.domain.source.issues import SourceIssue
from openhasp_config_manager.gui.domain.source.objects import scan_objects
from openhasp_config_manager.gui.domain.source.syntax import Language


def _content(text: str, column: int, issues=(), language=Language.JSONL, variable_help=lambda line, column: None):
    objects = scan_objects(text) if language == Language.JSONL else []
    return card_content(
        language,
        text,
        text.split("\n")[0],
        1,
        column,
        list(issues),
        lambda line: next((o for o in objects if o.start_line <= line <= o.end_line), None),
        variable_help,
    )


class TestCardContent:
    def test_a_property_is_explained(self):
        found = _content('{"w": 1}', 2)
        assert found.help.name == "w" and not found.issues

    def test_issues_come_with_the_explanation(self):
        found = _content('{"w": 1}', 2, [SourceIssue(1, 1, 3, Severity.ERROR, "Broken")])
        assert found.issues == [(Severity.ERROR, "Broken")] and found.help.name == "w"

    def test_a_variable_is_asked_for_when_no_property_is_there(self):
        asked = []
        found = _content('{"h": "{{ a }}"}', 10, variable_help=lambda line, column: asked.append(column))
        assert asked == [10] and found.is_empty()

    def test_other_languages_have_no_help(self):
        assert _content("run x", 1, language=Language.CMD).is_empty()


class TestWordAt:
    def test_the_word_around_a_column(self):
        assert word_at('{"bg_color": 1}', 4) == (2, 10)
        assert word_at("a b", 1) == (0, 1)
        assert word_at("a  b", 2) == (2, 2)

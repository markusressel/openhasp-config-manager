"""The completion at the cursor (`gui/domain/source/completion_session.py`): what the widget editor's `QCompleter` offered."""

from openhasp_config_manager.gui.domain.source.completion_session import CompletionSources, choose, completion_at, help_of
from openhasp_config_manager.gui.domain.source.objects import scan_objects
from openhasp_config_manager.gui.domain.source.syntax import Language


def complete(line: str, language: Language = Language.JSONL, sources: CompletionSources = None, force: bool = False):
    """`|` marks the cursor in a line that is an object of its own."""
    column = line.index("|")
    text = line.replace("|", "")
    objects = scan_objects(text) if language == Language.JSONL else []
    found = objects[0] if objects else None
    return text, column, completion_at(text, column, language, found, 1, sources or CompletionSources(), force)


class TestCompletion:
    def test_the_properties_of_the_type_of_the_object(self):
        _, _, found = complete('{"obj": "btn", "tog|"}')
        assert found.kind == "property" and "toggle" in found.words
        assert help_of(found, "toggle") is not None

    def test_choosing_writes_the_key_and_offers_its_values(self):
        text, column, found = complete('{"obj": "btn", "alig|"}')
        chosen = choose(found, text, column, "align")
        line = text[: chosen.insertion.start] + chosen.insertion.text + text[chosen.insertion.end :]
        assert '"align":' in line and chosen.again

    def test_variables_of_a_template(self):
        sources = CompletionSources(variables=lambda: ["colors.bg", "colors.fg", "page"])
        text, column, found = complete('{"text": "{{ col|"}', sources=sources)
        assert found.kind == "variable" and found.words == ["colors.bg", "colors.fg"]
        assert help_of(found, "colors.bg") is None

    def test_nothing_without_a_prefix_unless_forced(self):
        assert complete('{"obj": "btn", "|"}')[2] is None
        assert complete('{"obj": "btn", "|"}', force=True)[2] is not None

    def test_a_run_of_a_cmd_file(self):
        sources = CompletionSources(run_targets=lambda: ["pages.jsonl", "boot.cmd"])
        text, column, found = complete("run L:/pa|", Language.CMD, sources)
        assert found.words == ["L:/pages.jsonl"]

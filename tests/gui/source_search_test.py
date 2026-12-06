"""Search and replace in the text of a file (`gui/domain/source/search.py`)."""

from openhasp_config_manager.gui.domain.source.search import Search, SearchQuery

TEXT = '{"text": "One"}\n{"text": "one two"}\n{"x": 10}'


def search(text: str, **options) -> Search:
    return Search(SearchQuery(text, **options))


class TestMatches:
    def test_case_word_and_regex(self):
        assert len(search("one").matches(TEXT)) == 2
        assert len(search("one", case_sensitive=True).matches(TEXT)) == 1
        assert len(search("tex", whole_word=True).matches(TEXT)) == 0
        assert search(r"\d+", regex=True).matches(TEXT) == [(TEXT.index("10"), TEXT.index("10") + 2)]

    def test_a_broken_expression_finds_nothing(self):
        broken = search("(", regex=True)
        assert not broken.valid and broken.matches(TEXT) == []
        assert search("(").valid

    def test_an_empty_text_is_no_search(self):
        assert not search("").active and search("").next_match(TEXT, 0, 0) is None


class TestNext:
    def test_next_wraps_around(self):
        found = search("text")
        first = found.next_match(TEXT, 0, 0)
        second = found.next_match(TEXT, *first)
        assert first[0] < second[0]
        assert found.next_match(TEXT, *second) == first

    def test_previous_wraps_around(self):
        found = search("text")
        first = found.next_match(TEXT, 0, 0)
        assert found.next_match(TEXT, *first, forward=False) != first
        assert found.next_match(TEXT, *found.next_match(TEXT, *first, forward=False), forward=False) == first


class TestReplace:
    def test_replace_all_with_groups(self):
        replaced, count = search(r'"(\w+)": (\d+)', regex=True).replace_all(TEXT, r'"\1": \2\2')
        assert count == 1 and '"x": 1010' in replaced

    def test_the_selected_match(self):
        found = search("one")
        start = TEXT.index("One")
        assert found.match_of(TEXT, start, start + 3) is not None
        assert found.match_of(TEXT, start, start + 2) is None

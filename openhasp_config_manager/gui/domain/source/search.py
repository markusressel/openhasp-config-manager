"""
Search and replace in the text of a file (the find bar of the text editor): the matches of a text or a regular
expression, the next one from a position (wrapping around), and the replacement with `\\1`..`\\9` for the groups. Qt-free;
the port of the widget editor's `EditorSearch`, which searched the `QTextDocument`.
"""

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

MAX_MATCHES = 1000
"""The most matches that are marked (and counted): the rest of a long file is not searched for the marks."""


@dataclass(frozen=True)
class SearchQuery:
    text: str
    case_sensitive: bool = False
    whole_word: bool = False
    regex: bool = False

    def pattern(self) -> Optional[re.Pattern]:
        """:return: the expression, None for an empty text. :raises re.error: for a regular expression that is broken"""
        if not self.text:
            return None
        pattern = self.text if self.regex else re.escape(self.text)
        if self.whole_word:
            pattern = rf"\b(?:{pattern})\b"
        return re.compile(pattern, 0 if self.case_sensitive else re.IGNORECASE)


class Search:
    """A query on a text: `valid` is False for a broken expression (it finds nothing then)."""

    def __init__(self, query: SearchQuery):
        self.query = query
        try:
            self._pattern = query.pattern()
            self.valid = True
        except re.error:
            self._pattern = None
            self.valid = False

    @property
    def active(self) -> bool:
        return self._pattern is not None

    def matches(self, text: str, limit: int = MAX_MATCHES) -> List[Tuple[int, int]]:
        """:return: (start, end) of the matches that are not empty, at most `limit`"""
        if self._pattern is None:
            return []
        result = []
        for match in self._pattern.finditer(text):
            if match.end() > match.start():
                result.append(match.span())
                if len(result) >= limit:
                    break
        return result

    def next_match(self, text: str, start: int, end: int, forward: bool = True) -> Optional[Tuple[int, int]]:
        """
        :param start: the selection (or the cursor) the search goes on from: forward after its end, back before its start
        :return: the next match, wrapping around the end (or the start) of the text; None if there is none
        """
        if self._pattern is None:
            return None
        if forward:
            for origin in (end, 0):
                for match in self._pattern.finditer(text, origin):
                    if match.end() > match.start():
                        return match.span()
            return None
        found = [span for span in self.matches(text, limit=len(text) + 1)]
        before = [span for span in found if span[1] <= start and span != (start, end)]
        if before:
            return before[-1]
        return found[-1] if found else None

    def match_of(self, text: str, start: int, end: int) -> Optional[re.Match]:
        """:return: the match that is exactly `text[start:end]` (the selected match), None if it is none"""
        if self._pattern is None or end <= start:
            return None
        match = self._pattern.fullmatch(text, start, end)
        return match

    def replace_all(self, text: str, replacement: str) -> Tuple[str, int]:
        """:return: the text with every match replaced, and how many were"""
        if self._pattern is None:
            return text, 0
        count = 0

        def replace(match: re.Match) -> str:
            nonlocal count
            if match.end() == match.start():
                return match.group(0)
            count += 1
            return expand(replacement, match)

        return self._pattern.sub(replace, text), count


def expand(replacement: str, match: re.Match) -> str:
    """The replacement with `\\1`..`\\9` replaced by the groups of the match (a group that took part in nothing is empty)."""
    result = replacement
    for group in range(min(len(match.groups()), 9), 0, -1):
        result = result.replace(f"\\{group}", match.group(group) or "")
    return result

"""
The completion of the text editor at the cursor: what the text before it asks for (a property, a value, a variable, a
placeholder, the path of an `!include`, a command of a .cmd file), the words to offer, the explanation of each, and what
choosing one writes. The port of the widget editor's `EditorCompletion` (which kept this in a `QCompleter`), on the text
of a line and the column of the cursor. Qt-free.
"""

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

from openhasp_config_manager.gui.domain.source.cmd_completion import (
    CMD_KINDS,
    cmd_help,
    cmd_insertion,
    cmd_words,
    continues,
    jsonl_object,
    jsonl_object_type,
)
from openhasp_config_manager.gui.domain.source.completion import (
    CompletionContext,
    Insertion,
    complete,
    completion_context,
    keys_for,
    placeholder_insertion,
    property_insertion,
    value_choice,
    value_insertion,
    value_words,
    variable_insertion,
)
from openhasp_config_manager.gui.domain.source.docs import (
    PropertyHelp,
    directive_help,
    object_type_at_line,
    placeholder_help,
    property_help,
)
from openhasp_config_manager.gui.domain.source.objects import SourceObject
from openhasp_config_manager.gui.domain.source.syntax import Language


@dataclass
class CompletionSources:
    """What a file can complete besides the words of openHASP, asked when needed."""

    variables: Callable[[], List[str]] = lambda: []
    """The names of the template variables the file can use."""
    include_paths: Callable[[], List[str]] = lambda: []
    """The files an `!include` can name."""
    run_targets: Callable[[], List[str]] = lambda: []
    """The names on the plate of the files a `run` of a .cmd file can name."""
    object_types: Callable[[], Dict[str, str]] = lambda: {}
    """The types of the objects by name (`p1b2` -> `btn`) a .cmd file changes."""


@dataclass(frozen=True)
class Completion:
    """What the cursor can complete: the words (the first one is highlighted) and what they complete."""

    words: List[str]
    context: CompletionContext
    object_type: Optional[str] = None

    @property
    def kind(self) -> str:
        return self.context.kind

    @property
    def prefix(self) -> str:
        return self.context.prefix


@dataclass(frozen=True)
class Chosen:
    """What choosing a word writes into its line (see `Insertion`), and whether the completion opens again right away."""

    insertion: Insertion
    again: bool = False


def completion_at(
    line: str,
    column: int,
    language: Language,
    object_at_line: Optional[SourceObject],
    line_number: int,
    sources: CompletionSources,
    force: bool = False,
) -> Optional[Completion]:
    """
    :param line: the text of the line of the cursor, `column` where the cursor is in it
    :param object_at_line: the object of the line (.jsonl), None outside of objects (for .cmd files the line is read)
    :param line_number: the line of the cursor (from 1)
    :param force: also without a typed prefix (Ctrl+Space)
    :return: what to offer, None if nothing
    """
    before = line[:column]
    if language == Language.CMD:
        # the object of a `jsonl` command, which is on its line only
        found = jsonl_object(line)
        object_line = 1
    else:
        found = object_at_line
        object_line = line_number
    context = completion_context(before, language, inside_object=found is not None)
    if context is None:
        return None
    if context.target is not None and context.kind in ("member", "member_value"):
        object_type = sources.object_types().get(context.target)
    elif language == Language.CMD and found is not None:
        object_type = jsonl_object_type(found, sources.object_types())
    else:
        object_type = object_type_at_line([] if found is None else [found], object_line)
    if context.kind in CMD_KINDS:
        words = cmd_words(context, sources.run_targets, object_type)
    else:
        present = [prop.key for prop in found.properties] if found is not None else []
        directive = found is not None and found.is_directive
        properties = keys_for(object_type, context.prefix, present, directive)
        paths = sources.include_paths() if context.kind == "include" else []
        values = value_words(object_type, context.key) if context.kind == "value" else []
        words = complete(context, properties, sources.variables() if context.kind == "variable" else [], paths, values)
    # as the list of the widget editor (a `QCompleter`) filtered them: what starts with the prefix, in any case
    words = [word for word in words if word.lower().startswith(context.prefix.lower())]
    if not words or (not force and not context.prefix):
        return None
    return Completion(words, context, object_type)


def help_of(completion: Completion, word: str) -> Optional[PropertyHelp]:
    """:return: the explanation of a word of the list, shown next to it while it is highlighted"""
    kind, context, object_type = completion.kind, completion.context, completion.object_type
    if kind in CMD_KINDS:
        return cmd_help(context, word, object_type)
    if kind == "property":
        return directive_help(word) or property_help(word, object_type)
    if kind == "placeholder":
        return placeholder_help(word, object_type)
    if kind == "value" and (choice := value_choice(object_type, context.key, word)) is not None:
        return PropertyHelp(word, choice.meaning, f"Value of `{context.key}`")
    return None


def choose(completion: Completion, line: str, column: int, word: str) -> Chosen:
    """:return: what choosing `word` writes into the line of the cursor (at `column`)"""
    kind, context, object_type = completion.kind, completion.context, completion.object_type
    if kind in CMD_KINDS:
        insertion = cmd_insertion(line, column, context, word, object_type)
    elif kind == "property":
        insertion = property_insertion(line, column, context, word, object_type)
    elif kind == "placeholder":
        insertion = placeholder_insertion(line, column, context, word)
    elif kind == "value":
        insertion = value_insertion(line, column, context, word, value_choice(object_type, context.key, word))
    elif kind == "variable":
        insertion = variable_insertion(line, column, context, word)
    else:
        insertion = Insertion(context.start, column, word, context.start + len(word))
    again = (kind in CMD_KINDS and continues(context, word, object_type)) or (
        kind == "property" and bool(value_words(object_type, word))
    )
    return Chosen(insertion, again)

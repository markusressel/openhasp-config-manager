"""Folding as a projection of a file (`gui/domain/source/folding.py`, Spike 2 of the move to Qt Quick)."""

import random

import pytest
from openhasp_config_manager.gui.domain.source.folding import PLACEHOLDER, Change, FoldedText, apply

TEXT = '{\n  "id": 1,\n  "x": 2\n}\n{\n  "id": 2\n}\n'
#       0  1           12        21 22 24        35 37


def obj(text: str, n: int):
    """The fold range of the `n`th object: from the end of its first line to the start of its `}`."""
    starts = [i for i, c in enumerate(text) if c == "{"]
    start = text.index("\n", starts[n])
    return start, text.index("}", start)


def folded(*objects: int) -> FoldedText:
    folded = FoldedText(TEXT)
    for n in objects:
        folded.fold(*obj(TEXT, n))
    return folded


def check(folded: FoldedText, view_before: str, changes):
    """The view that the widget has after applying the changes is the projection of the file."""
    if isinstance(changes, Change):
        changes = [changes]
    assert apply(view_before, [c for c in changes if c is not None]) == folded.view_text()


def test_view_text_replaces_a_fold_with_its_placeholder():
    assert folded(0).view_text() == "{" + PLACEHOLDER + '}\n{\n  "id": 2\n}\n'
    assert folded(0, 1).view_text() == "{ … }\n{ … }\n"


def test_fold_and_unfold_report_the_change_of_the_view():
    text = FoldedText(TEXT)
    view = text.view_text()
    change = text.fold(*obj(TEXT, 1))
    check(text, view, change)
    view = text.view_text()
    change = text.unfold(text.folds[0])
    check(text, view, change)
    assert text.view_text() == TEXT


def test_fold_all_and_unfold_all_apply_last_first():
    text = FoldedText(TEXT)
    view = text.view_text()
    changes = text.fold_all([obj(TEXT, 0), obj(TEXT, 1)])
    assert [c.position for c in changes] == sorted([c.position for c in changes], reverse=True)
    check(text, view, changes)
    view = text.view_text()
    check(text, view, text.unfold_all())
    assert text.view_text() == TEXT


def test_folding_a_folded_range_again_changes_nothing():
    text = folded(0)
    assert text.fold(*obj(TEXT, 0)) is None


def test_a_range_that_overlaps_a_fold_partly_cant_be_folded():
    text = folded(0)
    start, end = obj(TEXT, 0)
    with pytest.raises(ValueError):
        text.fold(start + 3, end + 3)


def test_an_outer_fold_absorbs_the_folds_inside_it():
    text = folded(0, 1)
    view = text.view_text()
    check(text, view, text.fold(0, len(TEXT)))
    assert len(text.folds) == 1
    view = text.view_text()
    check(text, view, text.unfold(text.folds[0]))
    assert text.view_text() == TEXT


def test_positions_map_both_ways_around_a_fold():
    text = folded(0)
    start, end = obj(TEXT, 0)
    assert text.to_view(start) == start
    assert text.to_view(end) == start + len(PLACEHOLDER)
    # after the fold, every position moves by what the fold hides
    assert text.to_view(len(TEXT)) == len(TEXT) - (end - start - len(PLACEHOLDER))
    for position in range(len(text.view_text()) + 1):
        if text.placeholder_at(position) is None:
            assert text.to_view(text.to_file(position)) == position


def test_positions_inside_a_fold_or_a_placeholder_go_to_an_edge_by_bias():
    text = folded(0)
    start, end = obj(TEXT, 0)
    assert text.to_view(start + 5, -1) == start
    assert text.to_view(start + 5, +1) == start + len(PLACEHOLDER)
    assert text.to_file(start + 1, -1) == start
    assert text.to_file(start + 1, +1) == end
    assert text.placeholder_at(start + 1) == (text.folds[0], start)
    assert text.placeholder_at(start) is None


def test_a_selection_across_a_placeholder_covers_the_whole_fold():
    text = folded(0)
    start, end = obj(TEXT, 0)
    assert text.to_file_range(0, start + 2) == (0, end)
    assert text.to_view_range(start + 3, end + 2) == (start, start + len(PLACEHOLDER) + 2)


def test_lines_map_both_ways():
    text = folded(0)
    # file lines 0..3 are the first object, folded into view line 0
    assert [text.view_line(line) for line in range(8)] == [0, 0, 0, 0, 1, 2, 3, 4]
    assert [text.file_line(line) for line in range(5)] == [0, 4, 5, 6, 7]


def test_typing_before_a_fold_moves_it():
    text = folded(1)
    view = text.view_text()
    assert text.edit_view(2, 0, "ab") is None
    assert text.text == TEXT[:2] + "ab" + TEXT[2:]
    assert text.view_text() == view[:2] + "ab" + view[2:]
    assert text.text[text.folds[0].start : text.folds[0].end] == TEXT[slice(*obj(TEXT, 1))]


def test_typing_right_before_and_right_after_a_placeholder_is_outside_the_fold():
    text = folded(0)
    start, _ = obj(TEXT, 0)
    stop = start + len(PLACEHOLDER)
    assert text.edit_view(stop, 0, "x") is None
    assert text.edit_view(start, 0, "y") is None
    assert text.view_text().startswith("{y" + PLACEHOLDER + "x}")
    assert text.text.startswith("{y\n") and '"x": 2\nx}' in text.text


def test_typing_into_a_placeholder_opens_the_fold_and_is_refused():
    text = folded(0, 1)
    start, _ = obj(TEXT, 0)
    view = text.view_text()
    edited = view[: start + 1] + "z" + view[start + 1 :]
    change = text.edit_view(start + 1, 0, "z")
    assert change is not None
    assert text.text == TEXT
    assert len(text.folds) == 1
    assert apply(edited, [change]) == text.view_text()


def test_a_backspace_after_a_placeholder_opens_the_fold():
    text = folded(0)
    start, _ = obj(TEXT, 0)
    stop = start + len(PLACEHOLDER)
    view = text.view_text()
    edited = view[: stop - 1] + view[stop:]
    change = text.edit_view(stop - 1, 1, "")
    assert text.text == TEXT and text.folds == ()
    assert apply(edited, [change]) == TEXT


def test_removing_a_whole_placeholder_removes_the_folded_text():
    text = folded(0)
    start, end = obj(TEXT, 0)
    assert text.edit_view(0, start + len(PLACEHOLDER) + 2, "") is None
    assert text.text == TEXT[end + 2 :]
    assert text.folds == ()


def test_replacing_a_selection_across_a_fold():
    text = folded(0, 1)
    view = text.view_text()
    # select from inside the first object's first line to the end of the second: both placeholders whole
    assert text.edit_view(1, len(view) - 2, "X") is None
    assert text.text == "{X\n"
    assert text.view_text() == "{X\n"


def test_an_edit_of_the_file_inside_a_fold_opens_it():
    text = folded(0, 1)
    view = text.view_text()
    position = TEXT.index('"x"')
    change = text.edit_file(position, 3, '"y"')
    check(text, view, change)
    assert len(text.folds) == 1
    assert '"y": 2' in text.view_text()


def test_undo_and_redo_restore_the_file_and_report_the_view_change():
    text = FoldedText(TEXT)
    text.edit_view(1, 0, "a")
    text.edit_view(2, 0, "b")
    text.fold(*obj(text.text, 1))
    view = text.view_text()
    change, cursor = text.undo()
    check(text, view, change)
    assert text.text == TEXT
    assert cursor == 1
    assert len(text.folds) == 1, "a fold the undo doesn't touch stays"
    view = text.view_text()
    change, cursor = text.redo()
    check(text, view, change)
    assert text.text.startswith("{ab")
    assert cursor == 3


def test_typing_in_a_row_is_one_step_and_a_cursor_move_starts_a_new_one():
    text = FoldedText(TEXT)
    for i, char in enumerate("abc"):
        text.edit_view(1 + i, 0, char)
    text.break_merge()
    text.edit_view(4, 0, "d")
    text.undo()
    assert text.text.startswith("{abc\n")
    text.undo()
    assert text.text == TEXT
    assert not text.can_undo


def test_backspaces_in_a_row_are_one_step():
    text = FoldedText("abcdef")
    text.edit_view(5, 1, "")
    text.edit_view(4, 1, "")
    text.edit_view(3, 1, "")
    assert text.text == "abc"
    text.undo()
    assert text.text == "abcdef"


def test_undo_of_removing_a_fold_brings_its_text_back_unfolded():
    text = folded(0)
    start, _ = obj(TEXT, 0)
    view = text.view_text()
    text.edit_view(0, start + len(PLACEHOLDER) + 2, "")
    view = text.view_text()
    change, _ = text.undo()
    check(text, view, change)
    assert text.text == TEXT


def test_amending_the_last_step_keeps_one_step_and_a_step_back_to_the_start_goes():
    # the changes of a color picker while it is open: one step to undo
    text = FoldedText('{"c": "#000000"}')
    text.break_merge()
    text.edit_file(6, 9, '"#FF0000"')
    text.edit_file(6, 9, '"#00FF00"', amend=True)
    assert text.text == '{"c": "#00FF00"}'
    text.undo()
    assert text.text == '{"c": "#000000"}' and not text.can_undo
    text.redo()
    assert text.text == '{"c": "#00FF00"}'

    # back to the color it started with: no step is left
    text = FoldedText('{"c": "#000000"}')
    text.edit_file(6, 9, '"#FF0000"')
    text.edit_file(6, 9, '"#000000"', amend=True)
    assert text.text == '{"c": "#000000"}' and not text.can_undo


def test_the_placeholder_of_a_character():
    text = folded(0)
    start, _ = obj(TEXT, 0)
    assert text.placeholder_of_char(start - 1) is None
    assert text.placeholder_of_char(start) is text.folds[0]
    assert text.placeholder_of_char(start + len(PLACEHOLDER) - 1) is text.folds[0]
    assert text.placeholder_of_char(start + len(PLACEHOLDER)) is None


def test_a_refused_edit_is_no_undo_step():
    text = folded(0)
    start, _ = obj(TEXT, 0)
    text.edit_view(start + 1, 0, "z")
    assert not text.can_undo


def test_random_edits_keep_view_and_file_consistent():
    """Random folds, edits of the view, undo and redo: the view the widget would have is always the projection."""
    rng = random.Random(4)
    for _ in range(200):
        source = "".join(rng.choice("ab\n{}") for _ in range(rng.randint(5, 40)))
        text = FoldedText(source)
        view = text.view_text()
        for _ in range(30):
            action = rng.random()
            if action < 0.3:
                start = rng.randrange(len(text.text) + 1)
                end = min(start + rng.randint(1, 8), len(text.text))
                if start < end and not any(f.start < end and f.end > start for f in text.folds):
                    view = apply(view, [text.fold(start, end)])
            elif action < 0.4 and text.folds:
                view = apply(view, [text.unfold(rng.choice(text.folds))])
            elif action < 0.8:
                position = rng.randrange(len(view) + 1)
                removed = rng.randint(0, min(3, len(view) - position))
                added = rng.choice(["", "x", "\n", "yz"])
                view = view[:position] + added + view[position + removed :]
                change = text.edit_view(position, removed, added)
                if change is not None:
                    view = apply(view, [change])
            else:
                result = text.undo() if action < 0.9 else text.redo()
                if result is not None:
                    view = apply(view, [result[0]])
            assert view == text.view_text()
            for fold in text.folds:
                assert text.view_slice(text.view_start(fold), text.view_start(fold) + 3) == PLACEHOLDER
            lines = view.split("\n")
            for number in range(len(lines)):
                assert text.view_line(text.file_line(number)) == number
        while text.can_undo:
            text.undo()
        assert text.text == source


class TestObjectRanges:
    def test_the_fold_of_an_object_keeps_its_first_line_and_its_bracket(self):
        from openhasp_config_manager.gui.domain.source.folding import fold_ranges
        from openhasp_config_manager.gui.domain.source.structure import TextStructure
        from openhasp_config_manager.gui.domain.source.syntax import Language

        structure = TextStructure(Language.JSONL)
        structure.update(TEXT)
        ranges = fold_ranges(TEXT, structure.foldable())
        assert list(ranges) == [1, 5]
        folded = FoldedText(TEXT)
        folded.fold(*ranges[1])
        assert folded.view_text() == "{" + PLACEHOLDER + "}\n" + TEXT[TEXT.index("}") + 2 :]

    def test_a_fold_that_is_no_object_anymore_opens(self):
        folded = folded_objects(0, 1)
        start, end = obj(TEXT, 1)
        before = folded.view_text()
        changes = folded.unfold_stale([(start, end)])
        assert [fold.start for fold in folded.folds] == [start]
        check(folded, before, changes)

    def test_folds_at_lines_and_over_ranges(self):
        folded = folded_objects(0)
        fold = folded.folds[0]
        assert folded.fold_at_line(0) is fold and folded.fold_at_line(1) is None
        assert folded.folds_over(fold.start + 1, fold.start + 1) == [fold]
        assert folded.folds_over(0, 1) == []


def folded_objects(*objects: int) -> FoldedText:
    return folded(*objects)

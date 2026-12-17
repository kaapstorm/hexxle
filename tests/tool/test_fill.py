import random

from testsweet import catch_exceptions, test

from hexxle.core.board import PuzzleError
from hexxle.fill import fill_text


@test
def fill_chooses_the_letter_that_makes_words():
    text = 'S T _ P\n\n---\nSTOP 🛑\n'
    out = fill_text(text, {'STOP', 'STEP'}, random.Random(1), 2)
    assert out in ('S T O P\n\n---\nSTOP 🛑\n', 'S T E P\n\n---\nSTOP 🛑\n')


@test
def fill_keeps_spaces_and_other_tiles():
    text = ' A _\n_   B\n\n---\nWORD\n'
    out = fill_text(text, {'WORD'}, random.Random(1), 1)
    assert len(out) == len(text)
    for before, after in zip(text, out):
        if before == '_':
            assert 'A' <= after <= 'Z'
        else:
            assert after == before


@test
def fill_without_gaps_returns_the_text_unchanged():
    text = 'S T O P\n\n---\nSTOP\n'
    assert fill_text(text, {'STOP'}, random.Random(1), 1) == text


@test
def fill_keeps_a_missing_final_newline():
    text = 'S T _ P\n\n---\nSTOP'
    out = fill_text(text, {'STOP'}, random.Random(1), 1)
    assert out.endswith('\n---\nSTOP')


@test
def fill_leaves_underscores_after_the_board_alone():
    text = 'S T _ P\n\n---\nSTOP\n--- bonus\n_\n'
    out = fill_text(text, {'STOP'}, random.Random(1), 1)
    assert out.endswith('\n---\nSTOP\n--- bonus\n_\n')
    assert '_' not in out.split('---')[0]


@test
def fill_reports_a_board_that_does_not_parse():
    with catch_exceptions() as caught:
        fill_text('S\tT _\n\n---\nSTOP\n', {'STOP'}, random.Random(1), 1)
    assert len(caught) == 1
    assert isinstance(caught[0], PuzzleError)

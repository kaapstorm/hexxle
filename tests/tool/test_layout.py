from testsweet import catch_exceptions, params, test

from hexxle.core.puzzle import parse_puzzle
from hexxle.errors import HexxleError
from hexxle.layout import (
    hexagon_cells,
    lower_bound,
    normalise_words,
    render_puzzle,
)

SUMMER = ['SUMMER', 'SWELTER', 'AIRCON', 'POOL', 'BRAAI', 'BEER', 'WINE',
          'EVENING', 'GLOAMING']


@test
@params([
    (SUMMER, 23),
    ([w for w in SUMMER if w != 'SWELTER'], 22),
    ([w for w in SUMMER if w not in ('SWELTER', 'WINE')], 21),
    (['FIANCEE', 'FENCE', 'FACE'], 7),
    (['DEEP', 'MULTIPLE', 'SUPERPOWER'], 16),
])
def lower_bound_counts_the_most_repeats_of_each_letter(words, expected):
    assert lower_bound(words) == expected


@test
def normalise_words_uppercases_and_deduplicates():
    assert normalise_words(['deep', 'DEEP', 'Deep', 'rain']) == [
        'DEEP', 'RAIN']


@test
@params([('ice',), ('braai!',), ('naïve',)])
def normalise_words_rejects_bad_words(word):
    with catch_exceptions() as caught:
        normalise_words(['deep', word])
    assert len(caught) == 1
    assert isinstance(caught[0], HexxleError)
    assert word in str(caught[0])


@test
@params([(2, 7), (3, 19), (4, 37)])
def hexagon_has_3n_n_minus_1_plus_1_cells(side, count):
    cells = hexagon_cells(side)
    assert len(cells) == len(set(cells)) == count
    assert len({(column + row) % 2 for column, row in cells}) == 1


@test
def hexagon_side_1_is_an_error():
    with catch_exceptions() as caught:
        hexagon_cells(1)
    assert len(caught) == 1
    assert isinstance(caught[0], HexxleError)


@test
def rendered_puzzle_parses_back():
    tiles = {(0, 0): 'S', (2, 0): 'T', (4, 0): 'O', (6, 0): 'P'}
    text = render_puzzle(tiles, {(1, 1)}, ['STOP'])
    assert text == 'S T O P\n _\n\n---\nSTOP\n'
    puzzle = parse_puzzle(text)
    assert len(puzzle.board.positions()) == 4
    assert puzzle.required == ['STOP']

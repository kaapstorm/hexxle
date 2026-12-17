import random
import time

from testsweet import catch_exceptions, params, test

from hexxle.core.board import Board
from hexxle.core.paths import find_paths
from hexxle.core.puzzle import parse_puzzle
from hexxle.errors import HexxleError
from hexxle.layout import (
    hexagon_cells,
    layout_hexagon,
    layout_min_tiles,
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


def assert_traceable(tiles, words):
    board = Board(dict(tiles))
    for word in words:
        assert find_paths(board, word), word


@test
@params([
    (['DEEP', 'MULTIPLE', 'SUPERPOWER'],),
    (['LIKE', 'DESERTS', 'MISS', 'RAIN'],),
    (['SUPER', 'SUPERPOWER'],),
])
def layout_hexagon_places_every_word(words):
    tiles = layout_hexagon(words, 3, random.Random(1), 20)
    assert tiles is not None
    assert set(tiles) <= set(hexagon_cells(3))
    assert_traceable(tiles, words)


@test
def layout_hexagon_refuses_words_that_cannot_fit():
    with catch_exceptions() as caught:
        layout_hexagon(SUMMER, 3, random.Random(1), 20)
    assert len(caught) == 1
    assert isinstance(caught[0], HexxleError)
    assert '23' in str(caught[0])
    assert '19' in str(caught[0])


@test
def layout_hexagon_gives_up_when_nothing_fits():
    assert layout_hexagon(
        ['ABCDEFG', 'ACEGBDF'], 2, random.Random(1), 5) is None


@test
def layout_min_tiles_reaches_the_known_minimum():
    words = ['FIANCEE', 'FENCE', 'FACE']
    tiles = layout_min_tiles(words, random.Random(1), 1)
    assert len(tiles) == 8
    assert_traceable(tiles, words)


@test
def layout_min_tiles_stops_at_the_lower_bound():
    start = time.monotonic()
    tiles = layout_min_tiles(['STOP', 'POTS'], random.Random(1), 20)
    assert len(tiles) == 4
    assert time.monotonic() - start < 5


@test
def layout_min_tiles_places_the_summer_words():
    tiles = layout_min_tiles(SUMMER, random.Random(1), 3)
    assert_traceable(tiles, SUMMER)
    assert len(tiles) <= 35


def is_connected(tiles):
    start = next(iter(tiles))
    seen = {start}
    todo = [start]
    while todo:
        column, row = todo.pop()
        for dc, dr in [(-2, 0), (2, 0), (-1, -1), (1, -1), (-1, 1), (1, 1)]:
            pos = (column + dc, row + dr)
            if pos in tiles and pos not in seen:
                seen.add(pos)
                todo.append(pos)
    return len(seen) == len(tiles)


@test
def layout_hexagon_handles_long_words_quickly():
    words = ['CONSTELLATION', 'STARS']
    start = time.monotonic()
    tiles = layout_hexagon(words, 4, random.Random(1), 5)
    assert time.monotonic() - start < 6
    assert tiles is not None
    assert_traceable(tiles, words)


@test
def layout_min_tiles_handles_long_words_quickly():
    start = time.monotonic()
    tiles = layout_min_tiles(['CONSTELLATION'], random.Random(1), 1)
    assert time.monotonic() - start < 3
    assert len(tiles) == 13
    assert_traceable(tiles, ['CONSTELLATION'])


@test
@params([(seed,) for seed in range(12)])
def layout_min_tiles_keeps_the_board_in_one_piece(seed):
    words = ['QUIZ', 'JAZZ', 'FOXY', 'WALTZ', 'NYMPH']
    tiles = layout_min_tiles(words, random.Random(seed), 0.5)
    assert is_connected(tiles)
    parse_puzzle(render_puzzle(tiles, set(), words))

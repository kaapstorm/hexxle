from testsweet import params, test

from hexxle.core.game import (
    ALREADY,
    BONUS,
    FOUND,
    HINTS_EDGES,
    HINTS_NONE,
    HINTS_STARTS,
    NOT_A_WORD,
    SINGLE_LETTER,
    TOO_SHORT,
    Game,
)
from hexxle.core.puzzle import parse_puzzle
from tests.core.examples import EIGHT_WORDS, EXAMPLE, FIVE_WORDS, FOUR_WORDS


def game(found=()):
    return Game(parse_puzzle(EXAMPLE), found)


def two_s(words):
    text = 'S T O P\n S\n---\n' + '\n'.join(words) + '\n'
    return Game(parse_puzzle(text))


@test
def classifies_each_submission():
    g = game()
    outcomes = [g.submit(w) for w in
                ['T', 'TA', 'TAX', 'EXACT', 'EXACT', 'LUXE', 'LUXE',
                 'ACED']]
    assert outcomes == [SINGLE_LETTER, TOO_SHORT, TOO_SHORT, FOUND,
                        ALREADY, BONUS, ALREADY, NOT_A_WORD]


@test
def tracks_progress_and_completion():
    g = game()
    g.submit('EXACT')
    g.submit('LUXE')
    before = (g.progress(), g.is_complete())
    g.submit('TAXI')
    after = (g.progress(), g.is_complete())
    assert before == ((1, 2, 1), False)
    assert after == ((2, 2, 1), True)


@test
def lists_found_words():
    g = game(['TAXI', 'LUXE', 'EXACT'])
    lists = (g.found_groups(), g.found_bonus(), g.found_words())
    assert lists == ([(4, ['TAXI']), (5, ['EXACT'])], ['LUXE'],
                     ['EXACT', 'LUXE', 'TAXI'])


@test
def drops_saved_words_that_left_the_puzzle():
    words = game(['EXACT', 'GONE']).found_words()
    assert words == ['EXACT']


@test
@params([
    ((1, 0), 1, False),   # T: TAXI starts; TAXI and EXACT use it
    ((3, 2), 1, False),   # E: EXACT starts and uses it
    ((5, 2), 0, False),   # I: TAXI uses it
    ((6, 1), 0, True),    # L: only the bonus word LUXE
])
def counts_starts_and_dims_tiles_no_word_needs(pos, starts, dimmed):
    g = game()
    assert g.starts(pos) == starts
    assert g.is_dimmed(pos) == dimmed


@test
def found_words_dim_tiles_and_stop_counting():
    g = game()
    g.submit('TAXI')
    after = (g.is_dimmed((5, 2)), g.starts((1, 0)), g.is_dimmed((1, 0)))
    assert after == (True, 0, False)


@test
def a_word_with_two_paths_counts_on_every_tile_it_could_start_on():
    g = two_s(['STOP', 'POTS'])
    tiles = [(0, 0), (1, 1), (2, 0), (6, 0)]
    before = [g.starts(p) for p in tiles]
    # The second S is only on STOP's other path, and is still needed.
    assert not g.is_dimmed((1, 1))
    g.submit('STOP')
    after = [g.starts(p) for p in tiles]
    assert before == [1, 1, 0, 1]
    assert after == [0, 0, 0, 1]


@test
def a_word_listed_twice_or_in_both_lists_counts_once_as_required():
    text = 'S T O P\n S\n---\nSTOP\nSTOP\n--- bonus\nSTOP\n'
    g = Game(parse_puzzle(text), ['STOP', 'STOP'])
    result = (g.progress(), g.submit('STOP'), g.found_bonus())
    assert result == ((1, 1, 0), ALREADY, [])


def game_of(text, found=()):
    return Game(parse_puzzle(text), found)


# The example with its bonus word required: three words.
THREE_WORDS = EXAMPLE.replace('--- bonus\n', '')
# The tiles that start most in the four-word and five-word puzzles.
M, F = (4, 1), (1, 2)


@test
@params([
    (EXAMPLE, [], HINTS_NONE),
    (EXAMPLE, ['LUXE'], HINTS_NONE),                # a bonus word
    (EXAMPLE, ['EXACT'], HINTS_STARTS),             # 1 of 2
    (THREE_WORDS, ['EXACT', 'TAXI'], HINTS_STARTS),  # 2 of 3
    (FOUR_WORDS, ['GENT', 'MAGE'], HINTS_STARTS),
    (FOUR_WORDS, ['GENT', 'MAGE', 'AGENT'], HINTS_EDGES),
    (FIVE_WORDS, ['ACNE', 'CANE'], HINTS_NONE),     # 2 of 5
    (FIVE_WORDS, ['ACNE', 'CANE', 'FINE'], HINTS_STARTS),
    (FIVE_WORDS, ['ACNE', 'CANE', 'FINE', 'FENCE'], HINTS_EDGES),
    (EIGHT_WORDS, ['RENT', 'TINE', 'TINY'], HINTS_NONE),
    (EIGHT_WORDS, ['RENT', 'TINE', 'TINY', 'WINE', 'INTER'],
     HINTS_STARTS),                                 # 5 of 8
    (EIGHT_WORDS, ['RENT', 'WINE', 'INTER', 'WINERY', 'WINTER',
                   'WINTERY'], HINTS_EDGES),        # 6 of 8
])
def the_hint_stage_follows_the_required_words_found(text, found, stage):
    assert game_of(text, found).hint_stage() == stage


@test
@params([
    # Two words by one edge and one by another.
    (FIVE_WORDS, [], F, 3, {(3, 2): 2, (0, 1): 1}),
    (FIVE_WORDS, ['FINE'], F, 2, {(3, 2): 1, (0, 1): 1}),
    (FIVE_WORDS, ['FINE', 'FIANCEE'], F, 1, {(0, 1): 1}),
    (FIVE_WORDS, ['FINE', 'FIANCEE', 'FENCE'], F, 0, {}),
    # MAGE can leave M by either A, so it counts at both.
    (FOUR_WORDS, [], M, 2, {(3, 0): 2, (3, 2): 1}),
    (FOUR_WORDS, ['MAGENTA'], M, 1, {(3, 0): 1, (3, 2): 1}),
    # A tile that starts nothing.
    (FOUR_WORDS, [], (0, 1), 0, {}),
])
def counts_words_by_where_they_start_and_leave(
        text, found, pos, starts, exits):
    g = game_of(text, found)
    assert g.starts(pos) == starts
    assert g.exits(pos) == exits

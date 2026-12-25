"""The hint numbers on the tiles, which come by stages."""

from playwright.sync_api import Page
from testsweet import params, test

from hexxle.core.paths import find_paths
from hexxle.core.puzzle import parse_puzzle
from hexxle.site import site_server
from tests.browser.support import (
    FINISH,
    HOLD_AT,
    centre,
    open_page,
    tile,
    trace,
    wait_until_ready,
)
from tests.core.examples import FIVE_WORDS, FOUR_WORDS
from tests.fixture_paths import HINT_PUZZLES

FOUR, FIVE = '2026-12-04_express', '2026-12-06_express'
# The tiles that start most in each.
M, F = (4, 1), (1, 2)
# The two As beside M.
A_UP, A_DOWN = (3, 0), (3, 2)


def find(page: Page, text: str, *words: str) -> None:
    """Trace each of ``words`` on the board of the puzzle ``text``."""
    board = parse_puzzle(text).board
    for word in words:
        trace(page, list(find_paths(board, word)[0]))


def numbers(page: Page, pos: tuple[int, int]) -> list[str]:
    """The hint numbers shown on the tile at ``pos``."""
    texts = tile(page, pos).locator('text:not(.letter)').all_text_contents()
    return [text for text in texts if text]


def faced(page: Page, text: str, pos: tuple[int, int]) -> dict:
    """The numbers at the edges of the tile at ``pos``, by the
    neighbouring tile each is nearest to."""
    neighbours = parse_puzzle(text).board.neighbours(pos)
    centres = {other: centre(tile(page, other)) for other in neighbours}
    found = {}
    edges = tile(page, pos).locator('.hint-edge')
    for index in range(edges.count()):
        edge = edges.nth(index)
        number = edge.text_content()
        if not number:
            continue
        x, y = centre(edge)
        nearest = min(centres, key=lambda other: (
            (centres[other][0] - x) ** 2 + (centres[other][1] - y) ** 2))
        assert nearest not in found, nearest
        found[nearest] = number
    return found


def sizes(page: Page, pos: tuple[int, int]) -> list[float]:
    """How wide each number at the edges of the tile at ``pos`` is."""
    edges = tile(page, pos).locator('.hint-edge')
    return [edges.nth(index).bounding_box()['width']
            for index in range(edges.count())
            if edges.nth(index).text_content()]


def at_the_edge_stage(page: Page) -> None:
    """Leave only MAGE, which sets off from M towards either A."""
    find(page, FOUR_WORDS, 'GENT', 'AGENT', 'MAGENTA')


@test
def before_half_there_are_no_numbers_but_starting_tiles_are_edged():
    with site_server(puzzles_dir=HINT_PUZZLES) as base:
        with open_page(base + '?p=' + FOUR) as page:
            find(page, FOUR_WORDS, 'GENT')
            shown = page.locator(
                'g.tile text:not(.letter)').all_text_contents()
            classes = tile(page, M).get_attribute('class').split()
    assert ''.join(shown) == ''
    assert 'starts' in classes


@test
def from_half_a_starting_tile_shows_its_count_above_the_letter():
    with site_server(puzzles_dir=HINT_PUZZLES) as base:
        with open_page(base + '?p=' + FIVE) as page:
            find(page, FIVE_WORDS, 'ACNE', 'CANE', 'FINE')
            shown = numbers(page, F)
            number = tile(page, F).locator('.hint-top').bounding_box()
            letter = tile(page, F).locator('.letter').bounding_box()
            hexagon = tile(page, F).locator('polygon').bounding_box()
    # FENCE and FIANCEE are left.
    assert shown == ['2']
    middle = hexagon['x'] + hexagon['width'] / 2
    assert abs(number['x'] + number['width'] / 2 - middle) < 1
    assert hexagon['y'] < number['y']
    assert number['y'] + number['height'] <= letter['y'] + 1


@test
def a_reloaded_puzzle_shows_the_stage_it_has_earned():
    with site_server(puzzles_dir=HINT_PUZZLES) as base:
        with open_page(base + '?p=' + FIVE) as page:
            find(page, FIVE_WORDS, 'ACNE', 'CANE', 'FINE')
            page.reload()
            wait_until_ready(page)
            shown = numbers(page, F)
    assert shown == ['2']


@test
def from_three_quarters_numbers_sit_where_the_words_set_off():
    with site_server(puzzles_dir=HINT_PUZZLES) as base:
        with open_page(base + '?p=' + FOUR) as page:
            at_the_edge_stage(page)
            top = tile(page, M).locator('.hint-top').text_content()
            edges = faced(page, FOUR_WORDS, M)
    assert top == ''
    assert edges == {A_UP: '1', A_DOWN: '1'}


@test
@params([
    ('rotate-right',),
    ('flip',),
])
def turned_or_mirrored_a_number_still_faces_the_next_letter(name):
    # At four of five, FIANCEE is left, and sets off towards I. One
    # number on the tile, so that an edge it was left at is not also
    # a right one.
    with site_server(puzzles_dir=HINT_PUZZLES) as base:
        with open_page(base + '?p=' + FIVE) as page:
            find(page, FIVE_WORDS, 'ACNE', 'CANE', 'FINE', 'FENCE')
            page.locator('#' + name).click()
            edges = faced(page, FIVE_WORDS, F)
    assert edges == {(3, 2): '1'}


@test
def a_word_found_on_a_turned_board_leaves_the_right_numbers():
    # At four of five, FIANCEE is left, and sets off towards I.
    with site_server(puzzles_dir=HINT_PUZZLES) as base:
        with open_page(base + '?p=' + FIVE) as page:
            find(page, FIVE_WORDS, 'ACNE', 'CANE', 'FINE')
            page.locator('#rotate-right').click()
            find(page, FIVE_WORDS, 'FENCE')
            edges = faced(page, FIVE_WORDS, F)
    assert edges == {(3, 2): '1'}


@test
def mid_turn_the_edge_numbers_are_upright_and_with_their_edges():
    with site_server(puzzles_dir=HINT_PUZZLES) as base:
        with open_page(base + '?p=' + FOUR, motion=True) as page:
            at_the_edge_stage(page)
            page.evaluate(FINISH)
            at_rest = sizes(page, M)
            page.locator('#rotate-right').click()
            page.evaluate(HOLD_AT, 0.5)
            edges = faced(page, FOUR_WORDS, M)
            mid_move = sizes(page, M)
    assert edges == {A_UP: '1', A_DOWN: '1'}
    # A "1" turned a twelfth of a turn has a wider box than one upright.
    assert len(mid_move) == len(at_rest) == 2
    for now, before in zip(mid_move, at_rest):
        assert abs(now - before) < 0.1 * before

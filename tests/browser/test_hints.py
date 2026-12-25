"""The hint numbers on the tiles, which come by stages."""

from playwright.sync_api import Page
from testsweet import test

from hexxle.core.paths import find_paths
from hexxle.core.puzzle import parse_puzzle
from hexxle.site import site_server
from tests.browser.support import open_page, tile, trace, wait_until_ready
from tests.core.examples import FIVE_WORDS, FOUR_WORDS
from tests.fixture_paths import HINT_PUZZLES

FOUR, FIVE = '2026-12-04_express', '2026-12-06_express'
# The tiles that start most in each.
M, F = (4, 1), (1, 2)


def find(page: Page, text: str, *words: str) -> None:
    """Trace each of ``words`` on the board of the puzzle ``text``."""
    board = parse_puzzle(text).board
    for word in words:
        trace(page, list(find_paths(board, word)[0]))


def numbers(page: Page, pos: tuple[int, int]) -> list[str]:
    """The hint numbers shown on the tile at ``pos``."""
    texts = tile(page, pos).locator('text:not(.letter)').all_text_contents()
    return [text for text in texts if text]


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

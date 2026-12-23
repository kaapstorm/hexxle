from playwright.sync_api import Page
from testsweet import test

from hexxle.site import site_server
from tests.browser.support import (
    centre,
    choose_puzzle,
    open_page,
    shown,
    tile,
    trace,
)
from tests.core.examples import PATHS
from tests.fixture_paths import PUZZLES

# Neighbours in the top row: A is to the right of T.
T, A = (1, 0), (3, 0)
EXACT = PATHS['EXACT']

CENTRES = """
() => Array.from(document.querySelectorAll('g.tile')).map((tile) => {
  const box = tile.getBoundingClientRect();
  return [tile.dataset.pos, Math.round(box.x + box.width / 2),
          Math.round(box.y + box.height / 2)];
})
"""
# Each tile's dimming and hint numbers, and whether it is still the
# element that MARK_TILES marked.
TILE_STATE = """
() => Array.from(document.querySelectorAll('g.tile')).map((tile) => [
  tile.dataset.pos, tile.classList.contains('dimmed'),
  tile.querySelector('.hint-starts').textContent,
  tile.querySelector('.hint-uses').textContent, tile.kept === true,
])
"""
MARK_TILES = """
() => document.querySelectorAll('g.tile').forEach((tile) => {
  tile.kept = true;
})
"""


def press(page: Page, *names: str) -> None:
    for name in names:
        page.locator('#' + name).click()


def step(page: Page) -> tuple[float, float]:
    """How far A's centre is from T's, across and down the screen."""
    tx, ty = centre(tile(page, T))
    ax, ay = centre(tile(page, A))
    return ax - tx, ay - ty


@test
def rotate_turns_the_board_a_sixth_clockwise():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        before = step(page)
        press(page, 'rotate')
        across, down = step(page)
    assert before[0] > 0 and abs(before[1]) < 1
    assert 0 < across < down


@test
def flip_mirrors_the_board():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        press(page, 'flip')
        across, down = step(page)
    assert across < 0 and abs(down) < 1


@test
def rotate_after_flip_still_turns_clockwise():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        press(page, 'flip', 'rotate')
        across, down = step(page)
    assert down < across < 0


@test
def six_rotations_and_two_flips_restore_the_board():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        before = page.evaluate(CENTRES)
        press(page, 'rotate', 'rotate', 'rotate', 'flip')
        between = page.evaluate(CENTRES)
        press(page, 'flip', 'rotate', 'rotate', 'rotate')
        after = page.evaluate(CENTRES)
    assert between != before
    assert after == before


@test
def a_word_is_found_on_a_turned_and_mirrored_board():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        press(page, 'rotate', 'flip')
        trace(page, EXACT)
        outcome = shown(page)
    assert outcome == ('found', 'EXACT', 'found!')


@test
def rotate_drops_a_trace_under_way():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        untouched = shown(page)
        trace(page, EXACT, release=False)
        # A second finger: the mouse is still held down on the board.
        page.evaluate("document.querySelector('#rotate').click()")
        marked = page.locator('g.tile.in-path').count()
        page.mouse.up()
        outcome = shown(page)
    assert marked == 0
    assert outcome == untouched


@test
def turning_keeps_the_tiles_with_their_hints_and_dimming():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        trace(page, EXACT)
        page.evaluate(MARK_TILES)
        before = page.evaluate(TILE_STATE)
        press(page, 'rotate', 'flip')
        after = page.evaluate(TILE_STATE)
    assert all(state[-1] for state in before)
    assert any(state[1] for state in before)
    assert after == before


@test
def another_puzzle_and_the_first_again_are_shown_unturned():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        first = page.evaluate(CENTRES)
        choose_puzzle(page, 1)
        second = page.evaluate(CENTRES)
        choose_puzzle(page, 0)
        press(page, 'rotate', 'flip')
        choose_puzzle(page, 1)
        second_again = page.evaluate(CENTRES)
        choose_puzzle(page, 0)
        first_again = page.evaluate(CENTRES)
    assert second_again == second
    assert first_again == first


@test
def rotate_and_flip_are_square_and_top_right():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        rotate = page.locator('#rotate').bounding_box()
        flip = page.locator('#flip').bounding_box()
        puzzles = page.locator('#show-puzzles').bounding_box()
        heading = page.locator('h1').bounding_box()
        board = page.locator('svg#board').bounding_box()
        labels = [
            page.locator('#' + name).get_attribute('aria-label')
            for name in ('rotate', 'flip')
        ]
    assert labels == ['Rotate clockwise', 'Flip horizontally']
    assert heading['x'] + heading['width'] / 2 < rotate['x']
    assert rotate['x'] + rotate['width'] <= flip['x']
    assert abs(rotate['y'] - puzzles['y']) < 1
    for box in (rotate, flip):
        assert abs(box['width'] - box['height']) < 1
        assert box['height'] > puzzles['height']
        assert box['y'] + box['height'] < board['y']

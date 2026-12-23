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

EXPRESS = '?p=2026-11-18_express'
# How many animations the board is running.
MOVING = """
() => document.querySelector('svg#board')
  .getAnimations({subtree: true}).length
"""
# Hold every animation at a fraction of its way through.
HOLD_AT = """
(fraction) => document.getAnimations().forEach((animation) => {
  animation.pause();
  animation.currentTime =
    fraction * animation.effect.getComputedTiming().duration;
})
"""
FINISH = """
() => document.getAnimations().forEach((animation) => animation.finish())
"""
WIDEST_TILE = """
() => Math.max(...Array.from(document.querySelectorAll('g.tile polygon'))
  .map((tile) => tile.getBoundingClientRect().width))
"""
# How wide the first tile's letter is drawn, against its tile.
LETTER_TO_TILE = """
() => {
  const tile = document.querySelector('g.tile');
  return tile.querySelector('.letter').getBoundingClientRect().width
    / tile.querySelector('polygon').getBoundingClientRect().width;
}
"""


def press(page: Page, *names: str) -> None:
    for name in names:
        page.locator('#' + name).click()


def step(page: Page) -> tuple[float, float]:
    """How far A's centre is from T's, across and down the screen."""
    tx, ty = centre(tile(page, T))
    ax, ay = centre(tile(page, A))
    return ax - tx, ay - ty


def hint_is_upper_left(page: Page) -> bool:
    """Whether T's first hint number is drawn up and left of its tile."""
    hint_x, hint_y = centre(tile(page, T).locator('.hint-starts'))
    tile_x, tile_y = centre(tile(page, T).locator('polygon'))
    return hint_x < tile_x and hint_y < tile_y


def same_places(one: list, other: list) -> bool:
    """Whether two CENTRES results agree to within a pixel."""
    return len(one) == len(other) and all(
        a[0] == b[0] and abs(a[1] - b[1]) <= 1 and abs(a[2] - b[2]) <= 1
        for a, b in zip(one, other)
    )


def settled(base: str, *names: str) -> list:
    """Where the tiles are after pressing ``names`` with no motion."""
    with open_page(base) as page:
        press(page, *names)
        return page.evaluate(CENTRES)


@test
def rotate_right_turns_the_board_a_sixth_clockwise():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        before = step(page)
        press(page, 'rotate-right')
        across, down = step(page)
    assert before[0] > 0 and abs(before[1]) < 1
    assert 0 < across < down


@test
def rotate_left_turns_the_board_a_sixth_counter_clockwise():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        press(page, 'rotate-left')
        across, down = step(page)
    assert 0 < across < -down


@test
def flip_mirrors_the_board():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        press(page, 'flip')
        across, down = step(page)
    assert across < 0 and abs(down) < 1


@test
def rotate_right_after_flip_still_turns_clockwise():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        press(page, 'flip', 'rotate-right')
        across, down = step(page)
    assert down < across < 0


@test
def rotate_left_after_flip_still_turns_counter_clockwise():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        press(page, 'flip', 'rotate-left')
        across, down = step(page)
    assert -down < across < 0


@test
def rotate_left_undoes_rotate_right():
    for first in ((), ('flip',)):
        with site_server(puzzles_dir=PUZZLES) as base:
            with open_page(base + EXPRESS) as page:
                press(page, *first)
                before = page.evaluate(CENTRES)
                press(page, 'rotate-right', 'rotate-left')
                after = page.evaluate(CENTRES)
        assert same_places(after, before), first


@test
def six_rotations_and_two_flips_restore_the_board():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        before = page.evaluate(CENTRES)
        press(page, 'rotate-right', 'rotate-right', 'rotate-right', 'flip')
        between = page.evaluate(CENTRES)
        press(page, 'flip', 'rotate-right', 'rotate-right', 'rotate-right')
        after = page.evaluate(CENTRES)
    assert between != before
    assert after == before


@test
def a_word_is_found_on_a_turned_and_mirrored_board():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        press(page, 'rotate-right', 'flip')
        trace(page, EXACT)
        outcome = shown(page)
    assert outcome == ('found', 'EXACT', 'found!')


@test
def rotate_drops_a_trace_under_way():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        untouched = shown(page)
        trace(page, EXACT, release=False)
        # A second finger: the mouse is still held down on the board.
        page.evaluate("document.querySelector('#rotate-right').click()")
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
        press(page, 'rotate-right', 'flip')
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
        press(page, 'rotate-right', 'flip')
        choose_puzzle(page, 1)
        second_again = page.evaluate(CENTRES)
        choose_puzzle(page, 0)
        first_again = page.evaluate(CENTRES)
    assert second_again == second
    assert first_again == first


@test
def the_three_buttons_are_square_and_in_order():
    names = ('rotate-left', 'flip', 'rotate-right')
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        boxes = [page.locator('#' + name).bounding_box() for name in names]
        puzzles = page.locator('#show-puzzles').bounding_box()
        heading = page.locator('h1').bounding_box()
        board = page.locator('svg#board').bounding_box()
        labels = [
            page.locator('#' + name).get_attribute('aria-label')
            for name in names
        ]
    assert labels == [
        'Rotate counter-clockwise', 'Flip horizontally', 'Rotate clockwise']
    assert heading['x'] + heading['width'] <= boxes[0]['x']
    for one, next_one in zip(boxes, boxes[1:]):
        assert one['x'] + one['width'] <= next_one['x']
    for box in boxes:
        assert abs(box['width'] - box['height']) < 1
        assert box['height'] > puzzles['height']
        assert box['y'] + box['height'] <= puzzles['y']
        assert box['y'] + box['height'] < board['y']


@test
def a_move_starts_where_the_board_was_and_ends_where_it_belongs():
    for names in (
        ('rotate-right',), ('flip',), ('flip', 'rotate-right'),
        ('rotate-left',), ('flip', 'rotate-left'),
    ):
        with site_server(puzzles_dir=PUZZLES) as base:
            base += EXPRESS
            with open_page(base, motion=True) as page:
                press(page, *names[:-1])
                page.evaluate(FINISH)
                before = page.evaluate(CENTRES)
                press(page, names[-1])
                moving = page.evaluate(MOVING)
                page.evaluate(HOLD_AT, 0)
                start = page.evaluate(CENTRES)
                page.evaluate(FINISH)
                end = page.evaluate(CENTRES)
            want = settled(base, *names)
        assert moving > 0, names
        assert same_places(start, before), names
        assert same_places(end, want), names
        assert not same_places(end, before), names


@test
def halfway_through_a_rotation_right_the_board_is_turned_half_as_far():
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(base, motion=True) as page:
            press(page, 'rotate-right')
            page.evaluate(HOLD_AT, 0.25)
            upright = [hint_is_upper_left(page)]
            page.evaluate(HOLD_AT, 0.5)
            across, down = step(page)
            upright.append(hint_is_upper_left(page))
    # A twelfth of a turn: tan 30° is 0.58.
    assert across > 0 and 0.5 < down / across < 0.66
    assert upright == [True, True]


@test
def halfway_through_a_rotation_left_the_board_is_turned_half_as_far():
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(base, motion=True) as page:
            press(page, 'rotate-left')
            page.evaluate(HOLD_AT, 0.25)
            upright = [hint_is_upper_left(page)]
            page.evaluate(HOLD_AT, 0.5)
            across, down = step(page)
            upright.append(hint_is_upper_left(page))
    assert across > 0 and 0.5 < -down / across < 0.66
    assert upright == [True, True]


@test
def halfway_through_a_flip_the_board_is_edge_on():
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(base, motion=True) as page:
            press(page, 'flip')
            page.evaluate(HOLD_AT, 0.5)
            widest = page.evaluate(WIDEST_TILE)
    assert widest < 2


@test
def a_second_press_mid_move_ends_where_two_presses_end():
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(base, motion=True) as page:
            press(page, 'rotate-right')
            page.evaluate(HOLD_AT, 0.5)
            press(page, 'rotate-right')
            moving = page.evaluate(MOVING)
            page.evaluate(FINISH)
            end = page.evaluate(CENTRES)
        want = settled(base, 'rotate-right', 'rotate-right')
    assert moving > 0
    assert same_places(end, want)


@test
def rotate_left_mid_rotation_right_ends_where_the_board_began():
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(base + EXPRESS, motion=True) as page:
            before = page.evaluate(CENTRES)
            press(page, 'rotate-right')
            page.evaluate(HOLD_AT, 0.5)
            press(page, 'rotate-left')
            page.evaluate(FINISH)
            after = page.evaluate(CENTRES)
    assert same_places(after, before)


@test
def a_press_on_a_moving_board_starts_no_trace():
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(base, motion=True) as page:
            untouched = shown(page)
            press(page, 'rotate-right')
            page.evaluate(HOLD_AT, 0.5)
            trace(page, EXACT, release=False)
            marked = page.locator('g.tile.in-path').count()
            page.mouse.up()
            mid_move = shown(page)
            page.evaluate(FINISH)
            trace(page, EXACT)
            after = shown(page)
    assert marked == 0
    assert mid_move == untouched
    assert after == ('found', 'EXACT', 'found!')


@test
def a_puzzle_switched_to_mid_move_is_shown_at_rest():
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(base, motion=True) as page:
            choose_puzzle(page, 1)
            second = page.evaluate(CENTRES)
            choose_puzzle(page, 0)
            press(page, 'rotate-right')
            page.evaluate(HOLD_AT, 0.5)
            choose_puzzle(page, 1)
            moving = page.evaluate(MOVING)
            second_again = page.evaluate(CENTRES)
    assert moving == 0
    assert second_again == second


@test
def with_reduced_motion_a_press_starts_no_animation():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        press(page, 'flip', 'rotate-right')
        moving = page.evaluate(MOVING)
        trace(page, EXACT)
        outcome = shown(page)
    assert moving == 0
    assert outcome == ('found', 'EXACT', 'found!')


@test
def letters_keep_their_shape_and_side_in_a_flip():
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(base, motion=True) as page:
            at_rest = page.evaluate(LETTER_TO_TILE)
            press(page, 'flip')
            ratios = []
            upright = []
            for fraction in (0.25, 0.75):
                page.evaluate(HOLD_AT, fraction)
                ratios.append(page.evaluate(LETTER_TO_TILE))
                upright.append(hint_is_upper_left(page))
    for ratio in ratios:
        assert abs(ratio - at_rest) < 0.1 * at_rest
    assert upright == [True, True]

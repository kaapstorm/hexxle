"""Where the pieces of the page are, in windows of different shapes."""

import json
from collections.abc import Iterator
from contextlib import contextmanager

from playwright.sync_api import Page
from testsweet import params, test

from hexxle.core.puzzle import parse_puzzle
from hexxle.site import site_server
from tests.browser.support import open_page
from tests.fixture_paths import LONG_PUZZLES, PUZZLES

# A small phone.
NARROW = {'width': 320, 'height': 640}
LONG = '2026-12-25'


@contextmanager
def long_list(size: dict) -> Iterator[Page]:
    """A window of ``size`` on a puzzle with all but one of its many
    words found: a list of found words too long for any screen."""
    path = LONG_PUZZLES / (LONG + '.txt')
    puzzle = parse_puzzle(path.read_text(encoding='utf-8'))
    saved = json.dumps({'words': list(puzzle.required)[1:]})
    seed = 'localStorage.setItem(%s, %s)' % (
        json.dumps('hexxle:' + LONG), json.dumps(saved))
    with site_server(puzzles_dir=LONG_PUZZLES) as base:
        with open_page(base, init_script=seed) as page:
            page.set_viewport_size(size)
            yield page


def heights(page: Page) -> list[int]:
    """How tall the page is, and how tall the window."""
    return page.evaluate(
        '[document.documentElement.scrollHeight, window.innerHeight]')


def scroll_list(page: Page) -> int:
    """Scroll the found words down a little; how far they went."""
    return page.locator('#found').evaluate(
        'el => { el.scrollTop = 80; return el.scrollTop; }')


def box(page: Page, selector: str) -> dict:
    return page.locator(selector).bounding_box()


def right(a_box: dict) -> float:
    return a_box['x'] + a_box['width']


def bottom(a_box: dict) -> float:
    return a_box['y'] + a_box['height']


def middle(a_box: dict) -> float:
    return a_box['y'] + a_box['height'] / 2


@test
def the_menu_button_is_left_of_the_title_and_matches_the_others():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        menu, heading = box(page, '#show-puzzles'), box(page, 'h1')
        rotate = box(page, '#rotate-left')
        name = page.locator('#show-puzzles').get_attribute('aria-label')
    assert name == 'Puzzles'
    assert right(menu) <= heading['x']
    assert abs(menu['y'] - rotate['y']) < 1
    assert (menu['width'], menu['height']) == (
        rotate['width'], rotate['height'])


@test
def the_date_line_is_below_the_board_and_above_the_count():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        board, title = box(page, '#board'), box(page, '#title')
        tally = box(page, '#tally')
    assert bottom(board) <= title['y']
    assert bottom(title) <= tally['y']


@test
def the_menu_opens_below_the_title_row_as_wide_and_next_in_line():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        page.locator('#show-puzzles').click()
        menu, row = box(page, '#puzzles'), box(page, 'header')
        page.locator('#show-puzzles').focus()
        page.keyboard.press('Tab')
        next_stop = page.evaluate('document.activeElement.closest("nav").id')
    assert 0 <= menu['y'] - bottom(row) < 12
    assert abs(menu['x'] - row['x']) < 1 and abs(right(menu) - right(row)) < 1
    # The puzzles come straight after the button that lists them.
    assert next_stop == 'puzzles'


@test
def on_a_narrow_screen_every_row_fits_and_the_date_is_one_line():
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(f'{base}?p=2026-11-18_express') as page:
            page.set_viewport_size(NARROW)
            header, title, tally = (
                box(page, selector)
                for selector in ('header', '#title', '#tally'))
            menu, heading = box(page, '#show-puzzles'), box(page, 'h1')
            orient, count = box(page, '#orient'), box(page, '#progress')
            lines = page.locator('#title').evaluate(
                'el => el.getBoundingClientRect().height'
                ' / parseFloat(getComputedStyle(el).lineHeight)')
    assert right(menu) <= heading['x']
    assert right(heading) <= orient['x']
    assert right(orient) <= right(header) + 1
    assert right(count) <= right(tally) + 1
    for row in (header, title, tally):
        assert row['x'] >= 0 and right(row) <= NARROW['width']
    assert lines < 1.5


@test
def the_board_is_where_it_will_be_before_the_buttons_are_shown():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        shown_at = box(page, '#board')['y']
        page.evaluate(
            "document.querySelectorAll('#show-puzzles, #orient, #share')"
            ".forEach((el) => { el.hidden = true; })")
        hidden_at = box(page, '#board')['y']
    assert shown_at == hidden_at


@test
# The second is short enough for the board to be limited by height.
@params([({'width': 390, 'height': 844},), ({'width': 390, 'height': 640},)])
def in_an_upright_window_the_list_scrolls_and_the_board_stays(size):
    with long_list(size) as page:
        before = box(page, '#board')
        scrolled = scroll_list(page)
        after, room = box(page, '#board'), box(page, '#found')
        count = box(page, '#tally')
        page_height, window_height = heights(page)
    assert page_height <= window_height
    assert scrolled == 80
    assert after == before
    # At least 9rem for the list, which starts close under the count.
    assert room['height'] >= 9 * 16 - 1
    assert room['y'] - bottom(count) < 8
    assert bottom(room) <= window_height


@test
def in_a_short_upright_window_the_page_scrolls_as_before():
    # Wide enough for the board to be limited by the window's height.
    with long_list({'width': 600, 'height': 600}) as page:
        page_height, window_height = heights(page)
        overflow = page.locator('#found').evaluate(
            'el => getComputedStyle(el).overflowY')
        count = box(page, '#tally')
    assert page_height > window_height
    assert overflow == 'visible'
    # The board and the rows around it are all on the first screen.
    assert bottom(count) <= window_height


@test
@params([({'width': 844, 'height': 390},), ({'width': 1280, 'height': 800},)])
def in_a_wide_window_the_words_are_beside_the_board(size):
    with long_list(size) as page:
        board, header = box(page, '#board'), box(page, 'header')
        title, tally = box(page, '#title'), box(page, '#tally')
        found = box(page, '#found')
        scrolled = scroll_list(page)
        moved = box(page, '#board')
        page_height, window_height = heights(page)
        page_width = page.evaluate('document.documentElement.scrollWidth')
    for part in (title, tally, found):
        assert part['x'] >= right(board)
    # The date line is level with the title's row.
    assert abs(middle(title) - middle(header)) < 2
    assert bottom(title) <= tally['y'] and bottom(tally) <= found['y']
    assert found['width'] <= 22 * 16
    assert page_height <= window_height
    assert page_width <= size['width']
    assert scrolled == 80
    assert moved == board
    assert bottom(board) <= window_height


@test
def a_sideways_phone_gives_the_board_most_of_its_height():
    with long_list({'width': 844, 'height': 390}) as page:
        board = box(page, '#board')
    # 157px of the 390 before the rows below the board moved aside.
    assert board['height'] >= 0.6 * 390


@test
def a_window_no_wider_than_tall_keeps_one_column():
    with long_list({'width': 800, 'height': 900}) as page:
        board, found = box(page, '#board'), box(page, '#found')
    assert found['y'] >= bottom(board)


@test
def the_menu_stays_in_the_board_s_column_in_a_wide_window():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        page.set_viewport_size({'width': 1280, 'height': 800})
        page.locator('#show-puzzles').click()
        menu, column = box(page, '#puzzles'), box(page, '#play')
    assert column['x'] <= menu['x'] and right(menu) <= right(column) + 1


@test
@params([
    ({'width': 704, 'height': 704}, 380),
    ({'width': 2560, 'height': 1440}, 1000),
])
def a_wide_window_of_any_size_gives_the_board_room(size, least):
    # A window only just wide enough for two columns, and a very large
    # one: neither column squeezes the board.
    with long_list(size) as page:
        board, found = box(page, '#board'), box(page, '#found')
    assert board['width'] >= least
    assert found['x'] >= right(board)


@test
def with_large_text_on_a_narrow_screen_the_turn_buttons_stay_on_the_row():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        page.set_viewport_size(NARROW)
        page.add_style_tag(content='html { font-size: 150%; }')
        menu, last = box(page, '#show-puzzles'), box(page, '#rotate-right')
    assert menu['x'] >= 0
    assert right(last) <= NARROW['width']

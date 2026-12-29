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
    """A window of ``size`` on a puzzle with half its many words found:
    a list of found words too long for any screen."""
    path = LONG_PUZZLES / (LONG + '.txt')
    puzzle = parse_puzzle(path.read_text(encoding='utf-8'))
    saved = json.dumps({'words': list(puzzle.required)[::2]})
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
def the_menu_opens_just_below_the_title_row():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        page.locator('#show-puzzles').click()
        menu, row = box(page, '#puzzles'), box(page, 'header')
    assert 0 <= menu['y'] - bottom(row) < 12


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
def a_board_as_tall_as_the_screen_allows_does_not_scroll_the_page():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        page.set_viewport_size({'width': 844, 'height': 390})
        heights = page.evaluate(
            '[document.documentElement.scrollHeight, window.innerHeight]')
    assert heights[0] <= heights[1], heights


@test
@params([({'width': 390, 'height': 844},), (NARROW,)])
def in_an_upright_window_the_list_scrolls_and_the_board_stays(size):
    with long_list(size) as page:
        before = box(page, '#board')
        scrolled = scroll_list(page)
        after, room = box(page, '#board'), box(page, '#found')
        page_height, window_height = heights(page)
    assert page_height <= window_height
    assert scrolled == 80
    assert after == before
    # At least 9rem for the list.
    assert room['height'] >= 9 * 16 - 1
    assert bottom(room) <= window_height


@test
def in_a_short_upright_window_the_page_scrolls_as_before():
    with long_list({'width': 320, 'height': 500}) as page:
        page_height, window_height = heights(page)
        overflow = page.locator('#found').evaluate(
            'el => getComputedStyle(el).overflowY')
    assert page_height > window_height
    assert overflow == 'visible'

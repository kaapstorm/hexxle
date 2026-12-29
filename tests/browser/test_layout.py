"""Where the pieces of the page are, in windows of different shapes."""

from playwright.sync_api import Page
from testsweet import test

from hexxle.site import site_server
from tests.browser.support import open_page
from tests.fixture_paths import PUZZLES

# A small phone.
NARROW = {'width': 320, 'height': 640}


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

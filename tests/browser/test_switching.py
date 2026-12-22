"""Switching to another puzzle in the running page."""

from collections.abc import Callable

from playwright.sync_api import Page, Route
from testsweet import params, test

from hexxle.site import site_server
from tests.browser.support import (
    FAILED_RESOURCE,
    MISSING_RESOURCE,
    choose_puzzle,
    open_page,
    show_puzzles,
    tile,
    trace,
)
from tests.core.examples import PATHS
from tests.fixture_paths import PUZZLES

EXPRESS = '2026-11-18_express'
# The express puzzle's only word.
STOP = [(0, 0), (2, 0), (4, 0), (6, 0)]
# A mark on the page that a reload would wipe out.
MARK = 'window.stayed = true'
STAYED = 'window.stayed === true'

EXPRESS_URL = '**/puzzles/2026-11-18_express.txt'
NEWEST_URL = '**/puzzles/2026-11-20.txt'
COULD_NOT_LOAD = (
    'Could not load the puzzle. Check your connection and try again.')

# A stand-in for the clipboard that keeps everything copied.
COUNT_CLIPBOARD = """
window.copies = [];
Object.defineProperty(navigator, 'clipboard', {value: {
    writeText: function (text) {
        window.copies.push(text);
        return Promise.resolve();
    },
}});
"""


@test
def switches_without_reloading():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        page.evaluate(MARK)
        choose_puzzle(page, 1)
        stayed = page.evaluate(STAYED)
        url = page.url
        title = page.locator('#title').text_content()
        tiles = page.locator('g.tile').count()
        menu_open = page.locator('nav#puzzles').is_visible()
        expanded = page.locator('#show-puzzles').get_attribute(
            'aria-expanded')
        show_puzzles(page)
        links = page.locator('nav#puzzles a')
        currents = [links.nth(n).get_attribute('aria-current')
                    for n in range(2)]
    assert stayed
    assert url == base + '?p=' + EXPRESS
    assert '18 Nov 2026' in title and 'express' in title
    assert tiles == 5
    assert not menu_open
    assert expanded == 'false'
    assert currents == [None, 'page']


@test
def a_puzzle_switched_to_plays_like_one_opened():
    # A second set of listeners would submit EXACT twice, and the
    # message would be 'Already found EXACT'.
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        choose_puzzle(page, 1)
        choose_puzzle(page, 0)
        trace(page, PATHS['EXACT'])
        message = page.locator('#message').text_content()
        progress = page.locator('#progress').text_content()
        hint = tile(page, (1, 0)).locator('text.hint-starts').text_content()
    assert message == 'Found EXACT!'
    assert progress == '1 of 2 words'
    assert hint == '1'


@test
def shows_saved_progress_for_the_puzzle_switched_to():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        trace(page, PATHS['EXACT'])
        choose_puzzle(page, 1)
        other = page.locator('#progress').text_content()
        found_other = page.locator('#found li').count()
        choose_puzzle(page, 0)
        back = page.locator('#progress').text_content()
        found_back = page.locator('#found li').all_text_contents()
    assert other == '0 of 1 words'
    assert found_other == 0
    assert back == '1 of 2 words'
    assert found_back == ['EXACT']


@test
def leaves_nothing_of_a_completed_puzzle_behind():
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(base + '?p=' + EXPRESS) as page:
            trace(page, STOP)
            completed = page.locator('body').get_attribute('class') or ''
            choose_puzzle(page, 0)
            after = page.locator('body').get_attribute('class') or ''
            message = page.locator('#message')
            text = message.text_content()
            outcome = message.get_attribute('data-outcome')
    assert 'complete' in completed.split()
    assert 'complete' not in after.split()
    assert text == ''
    assert outcome is None


@test
def shares_the_puzzle_switched_to():
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(base, init_script=COUNT_CLIPBOARD) as page:
            choose_puzzle(page, 1)
            page.locator('#share').click()
            page.wait_for_function('window.copies.length > 0')
            copies = page.evaluate('window.copies')
    assert len(copies) == 1
    assert copies[0].endswith('?p=' + EXPRESS)


@test
def switches_from_a_notice():
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(base + '?p=2020-01-01') as page:
            choose_puzzle(page, 0)
            classes = page.locator('body').get_attribute('class') or ''
            board_visible = page.locator('svg#board').is_visible()
            trace(page, PATHS['EXACT'])
            message = page.locator('#message').text_content()
            url = page.url
    assert 'notice' not in classes.split()
    assert board_visible
    assert message == 'Found EXACT!'
    assert url == base + '?p=2026-11-20'


@test
def choosing_the_puzzle_on_screen_only_closes_the_menu():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        page.evaluate(MARK)
        choose_puzzle(page, 0)
        stayed = page.evaluate(STAYED)
        url = page.url
        menu_open = page.locator('nav#puzzles').is_visible()
    assert stayed
    assert url == base          # no ?p= was pushed
    assert not menu_open


@test
def a_modified_click_is_left_to_the_browser():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        show_puzzles(page)
        with page.context.expect_page() as opened:
            page.locator('nav#puzzles a').nth(1).click(
                modifiers=['Control'])
        new_url = opened.value.url
        title = page.locator('#title').text_content()
        url = page.url
    assert new_url == base + '?p=' + EXPRESS
    assert '20 Nov 2026' in title
    assert url == base


def answer_express(action: Callable[[Route], None]) -> Callable[[Page], None]:
    """A ``prepare`` that has ``action`` answer for the express puzzle."""
    def prepare(page: Page) -> None:
        page.route(EXPRESS_URL, action)
    return prepare


@test
@params([
    (lambda route: route.abort(), (FAILED_RESOURCE,), COULD_NOT_LOAD),
    (lambda route: route.fulfill(status=404, body=''),
     (MISSING_RESOURCE,), 'Puzzle not found'),
    (lambda route: route.fulfill(status=200, body='A\tB\n---\nABAB\n'),
     (), 'This puzzle is broken'),
])
def keeps_the_board_when_a_puzzle_cannot_be_loaded(action, allowed, text):
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(
            base, prepare=answer_express(action), allow_errors=allowed,
        ) as page:
            choose_puzzle(page, 1)
            message = page.locator('#message')
            shown = message.text_content()
            outcome = message.get_attribute('data-outcome')
            url = page.url
            title = page.locator('#title').text_content()
            notice = page.locator('#notice').is_visible()
            trace(page, PATHS['EXACT'])
            played = message.text_content()
            show_puzzles(page)
            current = page.locator('nav#puzzles a').nth(0).get_attribute(
                'aria-current')
    assert shown.startswith(text)
    assert outcome == 'not_loaded'
    assert url == base
    assert '20 Nov 2026' in title
    assert not notice
    assert played == 'Found EXACT!'
    assert current == 'page'


@test
def replaces_the_notice_when_a_puzzle_cannot_be_loaded_from_one():
    abort = answer_express(lambda route: route.abort())
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(
            base + '?p=2020-01-01', prepare=abort,
            allow_errors=(FAILED_RESOURCE,),
        ) as page:
            choose_puzzle(page, 1)
            notice = page.locator('#notice').text_content()
            url = page.url
    assert notice == COULD_NOT_LOAD
    assert url == base + '?p=2020-01-01'


@test
@params([
    (lambda route: route.continue_(), ()),
    (lambda route: route.abort(), (FAILED_RESOURCE,)),
])
def a_late_puzzle_does_not_replace_a_later_choice(answer, allowed):
    held = []

    def hold(route: Route) -> None:
        held.append(route)

    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(
            base, prepare=answer_express(hold), allow_errors=allowed,
        ) as page:
            show_puzzles(page)
            page.locator('nav#puzzles a').nth(1).click()
            choose_puzzle(page, 0)      # the puzzle still on screen
            answer(held[0])
            page.wait_for_timeout(500)
            title = page.locator('#title').text_content()
            message = page.locator('#message').text_content()
            url = page.url
            ready = page.locator('html').get_attribute('data-ready')
    assert '20 Nov 2026' in title
    assert message == ''
    assert url == base
    assert ready == '1'


@test
def the_later_of_two_choices_wins():
    held = []

    def hold(route: Route) -> None:
        held.append(route)

    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(
            base + '?p=2020-01-01', prepare=answer_express(hold),
        ) as page:
            show_puzzles(page)
            page.locator('nav#puzzles a').nth(1).click()
            choose_puzzle(page, 0)
            held[0].continue_()
            page.wait_for_timeout(500)
            title = page.locator('#title').text_content()
            url = page.url
    assert '20 Nov 2026' in title
    assert url == base + '?p=2026-11-20'


@test
def choosing_the_puzzle_the_address_names_adds_no_history():
    # The newest puzzle fails at start-up, then loads from the list.
    def fail_once(page: Page) -> None:
        page.route(NEWEST_URL, lambda route: route.abort(), times=1)

    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(
            base, prepare=fail_once, allow_errors=(FAILED_RESOURCE,),
        ) as page:
            before = page.evaluate('history.length')
            choose_puzzle(page, 0)
            title = page.locator('#title').text_content()
            after = page.evaluate('history.length')
            url = page.url
    assert '20 Nov 2026' in title
    assert after == before
    assert url == base


@test
def a_puzzle_can_be_chosen_again_after_something_went_wrong():
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(base, allow_errors=('Traceback',)) as page:
            # Storage goes once the list is open, so that reading
            # saved progress fails only while the puzzle is opened.
            show_puzzles(page)
            page.evaluate(
                'window.realStorage = hexxleStorage;'
                ' hexxleStorage = undefined')
            choose_puzzle(page, 1)
            notice = page.locator('#notice').text_content()
            page.evaluate('hexxleStorage = window.realStorage')
            choose_puzzle(page, 0)
            title = page.locator('#title').text_content()
            board_visible = page.locator('svg#board').is_visible()
    assert notice == 'Something went wrong.'
    assert '20 Nov 2026' in title
    assert board_visible

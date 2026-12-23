import json
import tempfile
from pathlib import Path

from playwright.sync_api import Page
from testsweet import params, test

from hexxle.site import site_server
from tests.browser.support import (
    VIEWPORT,
    open_page,
    shown,
    tile,
    trace,
    wait_until_ready,
)
from tests.core.examples import EXAMPLE, PATHS
from tests.fixture_paths import PUZZLES

STORAGE_KEY = 'hexxle:2026-11-20'
# How long a message shows before it fades: MESSAGE_MS in readout.py.
MESSAGE_MS = 2800
# A small phone.
NARROW = {'width': 320, 'height': 640}

# Stand-ins for the clipboard, which records what is copied, refuses, or
# is missing as it is on a page that is not https or localhost.
RECORD_CLIPBOARD = """
Object.defineProperty(navigator, 'clipboard', {value: {
    writeText: function (text) {
        window.copied = text;
        return Promise.resolve();
    },
}});
"""
REFUSE_CLIPBOARD = """
Object.defineProperty(navigator, 'clipboard', {value: {
    writeText: function () { return Promise.reject(new Error('no')); },
}});
"""
NO_CLIPBOARD = """
Object.defineProperty(navigator, 'clipboard', {value: undefined});
"""

# Put nineteen letters before the word's emoji.
STRETCH_WORD = """
const word = document.querySelector('#word');
word.textContent = 'ABCDEFGHIJKLMNOPQRS' + word.textContent.slice(5);
"""

BREAK_STORAGE = """
Storage.prototype.getItem = function () { throw new Error('no storage'); };
Storage.prototype.setItem = function () { throw new Error('no storage'); };
"""


def play(page: Page, word: str) -> tuple[str | None, str, str]:
    """Trace ``word`` and return what is then shown above the board."""
    trace(page, PATHS[word])
    return shown(page)


def is_fading(page: Page) -> bool:
    classes = page.locator('#readout').get_attribute('class') or ''
    return 'fading' in classes.split()


def board_top(page: Page) -> float:
    return page.locator('svg#board').bounding_box()['y']


def hints(page: Page, pos: tuple[int, int]) -> tuple[str, str]:
    group = tile(page, pos)
    return (
        group.locator('text.hint-starts').text_content(),
        group.locator('text.hint-uses').text_content(),
    )


def is_dimmed(page: Page, pos: tuple[int, int]) -> bool:
    classes = tile(page, pos).get_attribute('class') or ''
    return 'dimmed' in classes.split()


def listed(page: Page, group: str) -> list[str]:
    selector = f'#found section[data-group="{group}"] li'
    return page.locator(selector).all_text_contents()


@test
def reports_each_outcome():
    words = ['TAX', 'EXACT', 'EXACT', 'LUXE', 'ACED']
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        outcomes = [play(page, word) for word in words]
    assert outcomes == [
        ('too_short', 'TAX', 'is too short'),
        ('found', 'EXACT', 'found!'),
        ('already', 'EXACT', 'already found'),
        ('bonus', 'LUXE', 'is a bonus word!'),
        ('not_a_word', 'ACED', 'is not in this puzzle'),
    ]


@test
def a_word_with_an_emoji_shows_it_when_found():
    themed = (EXAMPLE.replace('EXACT', 'EXACT \U0001f3af')
              .replace('TAXI', 'TAXI \U0001f695')
              .replace('LUXE', 'LUXE \u2728'))
    words = ['LUXE', 'EXACT', 'EXACT', 'TAXI']
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / '2026-11-20.txt').write_text(themed, encoding='utf-8')
        with site_server(puzzles_dir=Path(tmp)) as base:
            with open_page(base) as page:
                outcomes = [play(page, word)[1:] for word in words]
    assert outcomes == [
        ('LUXE \u2728', 'is a bonus word!'),
        ('EXACT \U0001f3af', 'found!'),
        ('EXACT \U0001f3af', 'already found'),
        ('TAXI \U0001f695', 'found! Puzzle complete!'),
    ]


@test
def the_message_fades_and_is_cleared():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        page.clock.install()
        play(page, 'EXACT')
        page.clock.run_for(MESSAGE_MS - 100)
        showing = shown(page), is_fading(page)
        page.clock.run_for(200)
        fading = shown(page), is_fading(page)
        page.clock.run_for(400)
        cleared = shown(page), is_fading(page)
    assert showing == (('found', 'EXACT', 'found!'), False)
    assert fading == (('found', 'EXACT', 'found!'), True)
    assert cleared == ((None, '', ''), False)


@test
def a_new_message_gets_its_full_time():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        page.clock.install()
        play(page, 'EXACT')
        page.clock.run_for(1500)
        play(page, 'LUXE')
        page.clock.run_for(MESSAGE_MS - 100)
        showing = shown(page), is_fading(page)
        page.clock.run_for(200)
        fading = is_fading(page)
        page.clock.run_for(400)
        cleared = shown(page)
    assert showing == (('bonus', 'LUXE', 'is a bonus word!'), False)
    assert fading
    assert cleared == (None, '', '')


@test
def tracing_replaces_an_outcome_at_once():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        page.clock.install()
        play(page, 'EXACT')
        trace(page, PATHS['TAX'], release=False)
        replaced = shown(page)
        # Past the time the first outcome would have faded and cleared.
        page.clock.run_for(MESSAGE_MS + 100)
        fading = is_fading(page)
        page.clock.run_for(500)
        later = shown(page)
        page.mouse.up()
    assert replaced == (None, 'TAX', '')
    assert not fading
    assert later == (None, 'TAX', '')


@test
def the_outcome_shows_above_the_board_and_moves_nothing():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        before = board_top(page)
        play(page, 'EXACT')
        word = page.locator('#word').bounding_box()
        message = page.locator('#message').bounding_box()
        during = board_top(page)
    assert word['y'] < message['y'] < before
    assert during == before


@test
def a_message_shown_during_a_fade_is_not_faded():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        page.clock.install()
        play(page, 'EXACT')
        page.clock.run_for(MESSAGE_MS + 100)
        was_fading = is_fading(page)
        play(page, 'LUXE')
        page.clock.run_for(1000)
        showing = shown(page), is_fading(page)
    assert was_fading
    assert showing == (('bonus', 'LUXE', 'is a bonus word!'), False)


@test
def shows_progress_and_found_words():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        before = page.locator('#progress').text_content()
        play(page, 'EXACT')
        play(page, 'LUXE')
        after = page.locator('#progress').text_content()
        five_letters = listed(page, '5')
        bonus = listed(page, 'bonus')
    assert before == '0 of 2 words'
    assert after == '1 of 2 words · 1 bonus'
    assert five_letters == ['EXACT']
    assert bonus == ['LUXE']


@test
def shows_hints_and_dims_tiles():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        t_before = hints(page, (1, 0))
        l_hints = hints(page, (6, 1))
        l_dimmed = is_dimmed(page, (6, 1))
        i_dimmed_before = is_dimmed(page, (5, 2))
        play(page, 'TAXI')
        i_dimmed_after = is_dimmed(page, (5, 2))
        t_after = hints(page, (1, 0))
    assert t_before == ('1', '2')
    assert l_hints == ('', '')
    assert l_dimmed
    assert not i_dimmed_before
    assert i_dimmed_after
    assert t_after == ('', '1')


@test
def completes_the_puzzle():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        play(page, 'EXACT')
        completed = play(page, 'TAXI')
        body_classes = page.locator('body').get_attribute('class') or ''
        bonus = play(page, 'LUXE')
    assert completed == ('found', 'TAXI', 'found! Puzzle complete!')
    assert 'complete' in body_classes.split()
    assert bonus == ('bonus', 'LUXE', 'is a bonus word!')


@test
def remembers_progress_across_reloads():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        play(page, 'EXACT')
        page.reload()
        wait_until_ready(page)
        progress = page.locator('#progress').text_content()
        again = play(page, 'EXACT')
    assert progress == '1 of 2 words'
    assert again == ('already', 'EXACT', 'already found')


@test
@params([('not json',), ('{"words": 7}',), ('[]',)])
def plays_despite_corrupt_saved_progress(value):
    script = 'localStorage.setItem(%s, %s);' % (
        json.dumps(STORAGE_KEY), json.dumps(value))
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(base, init_script=script) as page:
            progress = page.locator('#progress').text_content()
            played = play(page, 'EXACT')
    assert progress == '0 of 2 words'
    assert played == ('found', 'EXACT', 'found!')


@test
def plays_when_storage_is_unavailable():
    # open_page fails the test if the page logs any console error.
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(base, init_script=BREAK_STORAGE) as page:
            played = play(page, 'EXACT')
            progress = page.locator('#progress').text_content()
    assert progress == '1 of 2 words'
    assert played == ('found', 'EXACT', 'found!')


def share(page: Page) -> tuple[str | None, str, str]:
    """Press Share and return the message it leads to."""
    page.locator('#share').click()
    page.wait_for_function(
        "document.querySelector('#message').textContent !== ''")
    return shown(page)


@test
def sharing_copies_progress_and_a_link_to_the_puzzle():
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(base, init_script=RECORD_CLIPBOARD) as page:
            play(page, 'EXACT')
            page.clock.install()
            page.clock.run_for(5000)
            message = share(page)
            copied = page.evaluate('window.copied')
    assert message == ('copied', '', 'Copied to clipboard')
    assert copied == (
        'Hexxle · 20 Nov 2026\n'
        'Found 1 of 2 words.\n'
        f'{base}?p=2026-11-20')


@test
@params([(REFUSE_CLIPBOARD,), (NO_CLIPBOARD,)])
def sharing_says_when_it_could_not_copy(script):
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(base, init_script=script) as page:
            message = share(page)
    assert message == ('not_copied', '', 'Could not copy')


@test
def a_word_too_wide_for_the_screen_stays_on_its_line():
    # A puzzle may hold a long word with an emoji; were it to wrap, the
    # message would be pushed down over the board.
    themed = EXAMPLE.replace('EXACT', 'EXACT \U0001f3af')
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / '2026-11-20.txt').write_text(themed, encoding='utf-8')
        with site_server(puzzles_dir=Path(tmp)) as base:
            with open_page(base) as page:
                play(page, 'EXACT')
                short = page.locator('#word').bounding_box()
                page.evaluate(STRETCH_WORD)
                long = page.locator('#word').bounding_box()
                message = page.locator('#message').bounding_box()
                scrolls = page.evaluate(
                    'document.documentElement.scrollWidth'
                    ' > document.documentElement.clientWidth')
                top = board_top(page)
    middle = VIEWPORT['width'] / 2
    assert long['width'] > VIEWPORT['width']
    assert long['height'] == short['height']
    assert abs(long['x'] + long['width'] / 2 - middle) < 1
    assert message['y'] + message['height'] <= top
    assert not scrolls


@test
def share_is_below_puzzles_and_as_wide():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        puzzles = page.locator('#show-puzzles').bounding_box()
        share_box = page.locator('#share').bounding_box()
        heading = page.locator('h1').bounding_box()
        word = page.locator('#word').bounding_box()
    centre = heading['x'] + heading['width'] / 2
    assert abs(puzzles['x'] - share_box['x']) < 1
    assert abs(puzzles['width'] - share_box['width']) < 1
    assert share_box['x'] + share_box['width'] < centre
    assert puzzles['y'] + puzzles['height'] <= share_box['y']
    assert share_box['y'] + share_box['height'] <= word['y']


@test
def a_long_date_line_stops_short_of_the_buttons():
    with site_server(puzzles_dir=PUZZLES) as base:
        with open_page(f'{base}?p=2026-11-18_express') as page:
            page.set_viewport_size(NARROW)
            share_box = page.locator('#share').bounding_box()
            title = page.locator('#title').bounding_box()
            orient = page.locator('#orient').bounding_box()
            lines = page.locator('#title').evaluate(
                'el => el.getBoundingClientRect().height'
                ' / parseFloat(getComputedStyle(el).lineHeight)')
    assert share_box['x'] + share_box['width'] <= title['x']
    assert title['x'] + title['width'] <= orient['x']
    assert lines < 1.5

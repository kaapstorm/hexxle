from collections.abc import Callable
from contextlib import contextmanager
from typing import Iterator

from playwright.sync_api import (
    ConsoleMessage,
    Error,
    Locator,
    Page,
    sync_playwright,
)

VIEWPORT = {'width': 390, 'height': 844}
READY_TIMEOUT_MS = 30_000
STEPS_PER_TILE = 5
# Chromium's console error for any fetch answered with 404.
MISSING_RESOURCE = (
    'Failed to load resource: the server responded with a status of 404')
# Chromium's console error for a request that got no response, such as
# one aborted with ``route.abort()``.
FAILED_RESOURCE = 'Failed to load resource: net::ERR_FAILED'
# Chromium's console error for a fetch answered with 500.
SERVER_ERROR = (
    'Failed to load resource: the server responded with a status of 500')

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


def tile(page: Page, pos: tuple[int, int]) -> Locator:
    """The ``g.tile`` element at board position ``pos``."""
    column, row = pos
    return page.locator(f'g.tile[data-pos="{column},{row}"]')


def centre(locator: Locator) -> tuple[float, float]:
    """The centre of ``locator``'s bounding box, in page pixels."""
    box = locator.bounding_box()
    return box['x'] + box['width'] / 2, box['y'] + box['height'] / 2


def trace(
    page: Page,
    positions: list[tuple[int, int]],
    release: bool = True,
) -> None:
    """Drag the mouse through the tiles at ``positions``.

    Presses at the first tile's centre and moves to each following
    tile's centre in several steps. Releases at the end if ``release``.
    """
    page.mouse.move(*centre(tile(page, positions[0])))
    page.mouse.down()
    for pos in positions[1:]:
        page.mouse.move(*centre(tile(page, pos)), steps=STEPS_PER_TILE)
    if release:
        page.mouse.up()


def wait_until_ready(page: Page) -> None:
    """Wait until the page's Python has drawn the board and is playable."""
    page.wait_for_selector(
        'html[data-ready]', state='attached', timeout=READY_TIMEOUT_MS)


@contextmanager
def open_page(
    url: str,
    init_script: str | None = None,
    allow_missing: bool = False,
    prepare: Callable[[Page], None] | None = None,
    allow_errors: tuple[str, ...] = (),
    motion: bool = False,
) -> Iterator[Page]:
    """Open ``url`` in Chromium as a phone and wait for the page to render.

    ``init_script``, if given, is JavaScript run in the page before any
    of the page's own scripts, on every load. ``prepare``, if given, is
    called with the page before it is loaded, for example to add routes.

    The browser asks for reduced motion unless ``motion``, so the page
    animates nothing and a test can look at it at once.

    Fails if the page logs any console error or raises an uncaught
    exception, whether before or after it becomes ready. Console errors
    that start with one of ``allow_errors`` are not counted;
    ``allow_missing`` adds the browser's own error for a 404 response.
    """
    errors = []
    allowed = allow_errors + ((MISSING_RESOURCE,) if allow_missing else ())

    def on_console(message: ConsoleMessage) -> None:
        if message.type != 'error':
            return
        if any(message.text.startswith(prefix) for prefix in allowed):
            return
        errors.append(message.text)

    def on_page_error(error: Error) -> None:
        errors.append(str(error))

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            context = browser.new_context(
                viewport=VIEWPORT,
                has_touch=True,
                reduced_motion='no-preference' if motion else 'reduce',
            )
            page = context.new_page()
            page.on('console', on_console)
            page.on('pageerror', on_page_error)
            if init_script is not None:
                page.add_init_script(init_script)
            if prepare is not None:
                prepare(page)
            page.goto(url)
            try:
                wait_until_ready(page)
            except Exception:
                raise AssertionError(
                    f'page never became ready; console errors: {errors}'
                ) from None
            yield page
        finally:
            browser.close()
    assert errors == [], errors


def shown(page: Page) -> tuple[str | None, str, str]:
    """The message's outcome, the word line and the message line."""
    message = page.locator('#message')
    return (
        message.get_attribute('data-outcome'),
        page.locator('#word').text_content(),
        message.text_content(),
    )


def show_puzzles(page: Page) -> list[str]:
    """Open the puzzles list and return its links' hrefs."""
    page.locator('#show-puzzles').click()
    links = page.locator('nav#puzzles a')
    links.first.wait_for()
    return [
        links.nth(index).get_attribute('href')
        for index in range(links.count())
    ]


def choose_puzzle(page: Page, nth: int) -> None:
    """Choose link ``nth`` in the puzzles list and wait for the switch."""
    if not page.locator('nav#puzzles').is_visible():
        show_puzzles(page)
    page.locator('nav#puzzles a').nth(nth).click()
    wait_until_ready(page)

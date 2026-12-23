"""Choose a puzzle, load it and start the game.

A puzzle is chosen in three ways. At start-up, ``?p=<identifier>``
picks it; without that, the first in the index (the newest). From the
puzzles list, the puzzle is shown in the running page and the address
is then set to its URL. Back and Forward change the address, and the
puzzle it names is shown. Only start-up loads the page.

Problems are shown in ``#notice`` instead of a board, except that a
puzzle chosen from the list which cannot be opened leaves the board on
screen alone and is reported in the message line.

A 404 resolves normally, so it is found from ``response.status``. A
fetch that gets no response at all (offline) rejects; an awaited
rejection arrives as a catchable Python exception. Only a JS function
that throws synchronously cannot be caught from MicroPython (see
``storage.js``).
"""

import asyncio
import io
import sys

from pyscript import document, fetch, window
from pyscript.ffi import create_proxy

import store
from board_view import BoardView
from game_view import GameView
from hexxle.core.board import PuzzleError
from hexxle.core.game import BONUS, FOUND, Game
from hexxle.core.index import (
    INDEX_NAME,
    PUZZLES_DIR,
    choose,
    file_name_of,
    parse_index,
)
from hexxle.core.puzzle import parse_puzzle
from orient_buttons import OrientButtons
from puzzle_list import PuzzleList
from readout import Readout
from share import ShareButton

PUZZLES = './' + PUZZLES_DIR + '/'
NO_PUZZLES = 'No puzzles yet'
NOT_FOUND = 'Puzzle not found'
BROKEN = 'This puzzle is broken'
COULD_NOT_LOAD = 'Could not load the puzzle. Try again.'
SOMETHING_WRONG = 'Something went wrong.'
HTTP_NOT_FOUND = 404
# The kind of message that says a chosen puzzle could not be opened.
NOT_LOADED = 'not_loaded'


class LoadError(Exception):
    """The server could not be reached or did not send the file."""


class Unplayable(Exception):
    """The puzzle is missing or broken; the message is for the player."""


# The identifiers in the index, newest first.
index = []
# The identifier of the puzzle on screen; ``None`` under a notice.
current = None
game = None
# The number of the latest request to open a puzzle; start-up's is 0.
# A request that is no longer the latest when its file arrives is
# dropped.
latest = 0
# Built once there is an index, whether or not a puzzle can be shown.
puzzle_list = None
# Built when the first puzzle is shown. All six are kept for the life
# of the page, since those that listen for events start doing so when
# built.
readout = None
board_view = None
game_view = None
share_button = None
orient_buttons = None


def on_submit(word):
    outcome = game.submit(word)
    game_view.show_outcome(outcome, word)
    if outcome in (FOUND, BONUS):
        store.save(current, game)
        game_view.refresh()
    if outcome == FOUND:
        board_view.show_hints(game)


async def fetch_text(url):
    """The text at ``url``, or ``None`` if the server answered 404.

    Raises ``LoadError`` if there is no response or another error status.
    """
    try:
        # 'no-cache' revalidates, so a newly published or replaced
        # puzzle shows up without a hard reload.
        response = await fetch(url, cache='no-cache')
        if response.ok:
            return await response.text()
    except Exception as error:
        # A rejected fetch: no response at all, or the body was cut off.
        raise LoadError('%s: %s' % (url, error))
    if response.status == HTTP_NOT_FOUND:
        return None
    raise LoadError('%s: status %d' % (url, response.status))


def requested_puzzle():
    """The ``p`` query parameter, or ``None`` if there is none."""
    params = window.URLSearchParams.new(window.location.search)
    if not params.has('p'):
        return None
    return params.get('p')


def show_notice(text):
    document.querySelector('#notice').textContent = text
    document.body.classList.add('notice')


def set_ready(is_ready):
    """Mark the page as settled, or as busy opening a puzzle."""
    if is_ready:
        document.documentElement.dataset.ready = '1'
    else:
        document.documentElement.removeAttribute('data-ready')


def log_error(error):
    """Write ``error`` and its traceback to the browser console."""
    trace = io.StringIO()
    sys.print_exception(error, trace)
    window.console.error(trace.getvalue())


async def load_index():
    """The identifiers in the index, newest first.

    A missing or empty index gives ``[]``. Raises ``LoadError`` if the
    index cannot be fetched or is not a JSON list.
    """
    text = await fetch_text(PUZZLES + INDEX_NAME)
    if text is None:
        return []
    try:
        return parse_index(text)
    except ValueError as error:
        raise LoadError('%s: %s' % (INDEX_NAME, error))


async def load_puzzle(ident):
    """Fetch the puzzle ``ident`` and the player's progress on it.

    Returns ``(puzzle, game)``. Raises ``Unplayable`` if the file is
    missing or broken, and ``LoadError`` if it cannot be fetched.
    """
    text = await fetch_text(PUZZLES + file_name_of(ident))
    if text is None:
        raise Unplayable(NOT_FOUND)
    try:
        puzzle = parse_puzzle(text)
    except PuzzleError as error:
        # What is wrong with it is for whoever published it, not the
        # player, and the message has to fit above the board.
        window.console.warn('Hexxle puzzle %s: %s' % (ident, error))
        raise Unplayable(BROKEN)
    saved = store.load(ident)
    loaded = Game(puzzle, saved)
    if saved:
        # Refresh the saved counts, which go stale if the puzzle was
        # republished, so the puzzles list shows the true progress.
        store.save(ident, loaded)
    return puzzle, loaded


def show_puzzle(ident, puzzle, loaded):
    """Put the puzzle ``ident`` on screen in place of whatever is there."""
    global current, game, readout, board_view, game_view, share_button
    global orient_buttons
    if board_view is None:
        readout = Readout()
        board_view = BoardView(on_submit, readout)
        game_view = GameView(readout)
        share_button = ShareButton(readout.show_message)
        orient_buttons = OrientButtons(
            board_view.rotate_left, board_view.flip,
            board_view.rotate_right)
    current = ident
    game = loaded
    board_view.show(puzzle.board)
    board_view.show_hints(loaded)
    game_view.show(loaded, ident)
    share_button.show(ident, loaded)
    orient_buttons.show()
    puzzle_list.set_current(ident)
    document.body.classList.remove('notice')


def replace_with_notice(text):
    """Show ``text`` in place of the board; no puzzle is then on screen."""
    global current, game
    if board_view is not None:
        # The board is hidden, so a trace on it could never be finished.
        board_view.end_trace()
    current = None
    game = None
    puzzle_list.set_current(None)
    show_notice(text)


def match_address():
    """Make the address name the puzzle on screen, if it names another.

    It names another after a choice from the puzzles list, and when
    Back or Forward changed it for a puzzle that was then dropped.
    """
    if choose(index, requested_puzzle()) != current:
        window.history.pushState(None, '', '?p=' + current)


def drop_requests():
    """Let no puzzle still on its way be shown; the page is settled."""
    global latest
    latest += 1
    set_ready(True)


def show_failure(text, from_menu):
    """Tell the player that a puzzle could not be opened.

    A puzzle chosen from the list leaves the board that is showing
    alone, and says so in the message line. Otherwise there is no board
    to keep, or the address no longer matches it, so a notice takes its
    place.
    """
    if from_menu and current is not None:
        match_address()
        readout.show_message(text, NOT_LOADED)
        return
    replace_with_notice(text)


async def open_puzzle(ident, from_menu, number):
    """Open the puzzle ``ident`` for request ``number``.

    ``from_menu`` says the player chose it from the puzzles list: the
    address is set to the puzzle's once it is showing, and if it cannot
    be opened, a board on screen is kept. A request that is no longer
    the latest when its file arrives shows nothing.
    """
    try:
        failure = None
        try:
            puzzle, loaded = await load_puzzle(ident)
        except Unplayable as error:
            failure = str(error)
        except LoadError as error:
            window.console.warn('Hexxle could not load: %s' % error)
            failure = COULD_NOT_LOAD
        if number != latest:
            return
        if failure is not None:
            show_failure(failure, from_menu)
            return
        show_puzzle(ident, puzzle, loaded)
        if from_menu:
            match_address()
    except Exception as error:
        log_error(error)
        if number == latest:
            replace_with_notice(SOMETHING_WRONG)
    finally:
        if number == latest:
            set_ready(True)


def request_puzzle(ident, from_menu):
    """Start opening the puzzle ``ident``, dropping any earlier request."""
    global latest
    latest += 1
    set_ready(False)
    asyncio.create_task(open_puzzle(ident, from_menu, latest))


def on_choose(ident):
    """The player picked ``ident`` from the puzzles list."""
    if ident == current:
        # Nothing to open, but a puzzle still on its way is dropped.
        drop_requests()
        match_address()
        return
    request_puzzle(ident, True)


def on_history(event):
    """Back or Forward changed the address: show the puzzle it names."""
    ident = choose(index, requested_puzzle())
    if ident is None:
        drop_requests()
        replace_with_notice(NOT_FOUND)
    elif ident == current:
        # Only the fragment changed, or the address has come back to
        # the puzzle on screen while another was on its way.
        drop_requests()
    else:
        request_puzzle(ident, False)


# Kept so that the listener lives as long as the page.
history_proxy = create_proxy(on_history)


async def start():
    """Load the index, set up the puzzles list and open a puzzle."""
    global index, puzzle_list
    index = await load_index()
    if not index:
        show_notice(NO_PUZZLES)
        return
    chosen = choose(index, requested_puzzle())
    puzzle_list = PuzzleList(index, chosen, on_choose)
    # Set as a property: ``window.addEventListener`` called from
    # MicroPython fails with 'Illegal invocation'.
    window.onpopstate = history_proxy
    if chosen is None:
        show_notice(NOT_FOUND)
        return
    await open_puzzle(chosen, False, latest)


# Whatever happens, the page ends up showing a board or a notice, and
# is marked ready.
try:
    # PyScript runs this file with top-level await enabled; no ``async``
    # attribute is needed on the script tag.
    await start()  # noqa: F704
except LoadError as error:
    window.console.warn('Hexxle could not load: %s' % error)
    show_notice(COULD_NOT_LOAD)
except Exception as error:
    log_error(error)
    show_notice(SOMETHING_WRONG)
finally:
    # Unless the player has already asked for another puzzle, whose
    # request marks the page ready itself.
    if latest == 0:
        set_ready(True)

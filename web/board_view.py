"""Draw the board in ``svg#board`` and let a finger trace words on it.

All rules live in ``hexxle.core``; this module only turns pointer events
into ``Trace`` calls, reflects the trace in the page (the word itself
through a ``Readout``) and shows the hint
numbers and dimming a ``Game`` reports for each tile. A pointer move
is the hot path, so it touches the DOM only when the trace changes.

The board can be shown turned and mirrored. Only this module knows:
the tiles are drawn once, each about its own centre, and turning or
mirroring moves them to where ``oriented`` says they are shown. The
trace, the hints and ``data-pos`` keep the puzzle's own positions. A
hint number at a tile's edge is the exception: it belongs to the
neighbour beyond that edge, so it is moved to the edge that neighbour
is now shown at.

A turn or a mirroring is seen as a move. The tiles are placed at once;
the group that holds them is then drawn where the board was a moment
ago, and the browser eases it to rest (see ``style.css``). While it
moves, the tiles are not where they are drawn, so no trace can begin.
"""

from pyscript import document, window
from pyscript.ffi import create_proxy, is_none

from hexxle.core.geometry import (
    MIRRORED,
    TURNED_BACK,
    TURNED_FORWARD,
    board_box,
    hex_corners,
    oriented,
    starting_shift,
    tile_at,
    tile_centre,
)
from hexxle.core.board import NEIGHBOUR_OFFSETS
from hexxle.core.game import HINTS_EDGES, HINTS_STARTS
from hexxle.core.trace import Trace

# SVG units per tile (hexagon circumradius); the viewBox scales them.
TILE_SIZE = 50
# The drawn hexagon is a little smaller than its cell, leaving a gap.
DRAWN_RATIO = 0.93
LETTER_RATIO = 0.8
# Hint numbers: small, clear of the letter. The one at the top of the
# tile is how many unfound required words can start here. Later, one at
# each edge takes its place: how many of them go on to the neighbour
# beyond that edge.
HINT_RATIO = 0.26
HINT_TOP_Y = 0.62
# How far an edge's number is from the tile's centre, as a share of the
# way to the neighbour's centre.
HINT_EDGE_REACH = 0.39
TRACE_WIDTH_RATIO = 0.3
# Room around the board so tile edges are not clipped.
MARGIN = 3
# For a turn either way and for a mirroring, three CSS transforms: the
# one that draws the board as it was, the one that keeps a letter
# upright meanwhile, and the one both come to rest at. Start and rest are the
# same functions, so the browser eases between them one function at a
# time.
MOVES = {
    TURNED_BACK: (
        'rotate(-60deg)', 'rotate(60deg)', 'rotate(0deg)'),
    TURNED_FORWARD: (
        'rotate(60deg)', 'rotate(-60deg)', 'rotate(0deg)'),
    MIRRORED: (
        'scaleX(-1)', 'scaleX(-1)', 'scaleX(1)'),
}


def _pos_key(pos):
    return '%d,%d' % pos


def _point(x, y):
    return '%.1f,%.1f' % (x, y)


class BoardView:
    def __init__(self, on_submit, readout):
        self._on_submit = on_submit
        self._readout = readout
        self._svg = document.querySelector('svg#board')
        self._board = None
        # Sixths of a turn clockwise, and whether then mirrored.
        self._turns = 0
        self._flipped = False
        # The board as shown, each of its positions' own position, and
        # where each of the board's own positions is shown.
        self._layout = None
        self._origin = {}
        self._shown_at = {}
        # The viewBox: ``(min_x, min_y, width, height)``.
        self._box = None
        # Holds the tiles and the trace line; moved as one piece.
        self._group = None
        self._trace = None
        self._line = None
        self._tiles = {}
        self._points = {}
        self._hints = {}
        # Each tile's edge texts by step, and its counts by neighbour.
        self._edges = {}
        self._exits = {}
        self._shown = []
        self._pointer = None
        self._to_svg = None
        self._top = 0
        self._handlers = [
            ('pointerdown', create_proxy(self._on_down)),
            ('pointermove', create_proxy(self._on_move)),
            ('pointerup', create_proxy(self._on_up)),
            ('pointercancel', create_proxy(self._on_cancel)),
            # Capture can also be lost without a pointerup (for example
            # to a context menu); treat that like a cancel.
            ('lostpointercapture', create_proxy(self._on_cancel)),
        ]
        for kind, handler in self._handlers:
            self._svg.addEventListener(kind, handler)

    def end_trace(self):
        """Drop a trace under way, as if it had never begun."""
        if self._pointer is None:
            return
        pointer = self._pointer
        self._trace.cancel()
        # Clears ``_pointer``, so the ``lostpointercapture`` that the
        # release causes is ignored.
        self._end()
        # A JS function that throws cannot be caught from MicroPython,
        # so release only a capture that is held.
        if self._svg.hasPointerCapture(pointer):
            self._svg.releasePointerCapture(pointer)

    def show(self, board):
        """Draw ``board`` in place of any other, ending a trace under way."""
        self.end_trace()
        self._board = board
        self._turns = 0
        self._flipped = False
        self._trace = Trace(board)
        self._draw()
        self._group = self._svg.querySelector('#tiles')
        self._line = self._svg.querySelector('#trace-line')
        self._tiles = {}
        self._hints = {}
        self._edges = {}
        self._exits = {}
        for pos in board.positions():
            group = self._svg.querySelector(
                'g.tile[data-pos="%s"]' % _pos_key(pos))
            self._tiles[pos] = group
            self._hints[pos] = group.querySelector('text.hint-top')
            self._edges[pos] = {
                step: group.querySelector(
                    'text.hint-edge[data-edge="%d,%d"]' % step)
                for step in NEIGHBOUR_OFFSETS}
        self._shown = []
        self._place()

    def rotate_right(self):
        """Turn the board a sixth of a turn clockwise, as seen."""
        self.end_trace()
        # The board is mirrored after it is turned, which reverses the
        # turn as seen: a mirrored board goes clockwise on screen when
        # it is turned back by one, which is five turns on.
        self._turns = (self._turns + (5 if self._flipped else 1)) % 6
        self._place(TURNED_BACK)

    def rotate_left(self):
        """Turn the board a sixth of a turn counter-clockwise, as seen."""
        self.end_trace()
        # ``rotate_right`` undone: back by one, or on by one if mirrored.
        self._turns = (self._turns + (1 if self._flipped else 5)) % 6
        self._place(TURNED_FORWARD)

    def flip(self):
        """Mirror the board left to right, as seen."""
        self.end_trace()
        self._flipped = not self._flipped
        self._place(MIRRORED)

    def _draw(self):
        """Draw every tile about its own centre; ``_place`` places them."""
        parts = ['<g id="tiles">']
        corners = ' '.join(
            _point(x, y)
            for x, y in hex_corners(0, 0, TILE_SIZE * DRAWN_RATIO))
        edges = ''.join(
            '<text class="hint-edge" data-edge="%d,%d" x="%.1f" y="%.1f" '
            'font-size="%.1f"></text>' % (
                step + tile_centre(step, TILE_SIZE * HINT_EDGE_REACH)
                + (TILE_SIZE * HINT_RATIO,))
            for step in NEIGHBOUR_OFFSETS)
        for pos in self._board.positions():
            parts.append(
                '<g class="tile" data-pos="%s">'
                '<polygon points="%s"></polygon>'
                '<text class="letter" x="0" y="0" font-size="%.1f">'
                '%s</text>'
                '<text class="hint-top" x="0" y="%.1f" '
                'font-size="%.1f"></text>'
                '%s</g>' % (
                    _pos_key(pos), corners,
                    TILE_SIZE * LETTER_RATIO, self._board.letter(pos),
                    -TILE_SIZE * HINT_TOP_Y, TILE_SIZE * HINT_RATIO,
                    edges))
        parts.append(
            '<polyline id="trace-line" points="" stroke-width="%.1f">'
            '</polyline></g>' % (TILE_SIZE * TRACE_WIDTH_RATIO))
        self._svg.innerHTML = ''.join(parts)

    def _place(self, back=None):
        """Fit the board's box and move each tile to where it is shown.

        ``back`` is ``TURNED_BACK``, ``TURNED_FORWARD`` or ``MIRRORED``
        if the board has just been turned or mirrored, which is then
        seen as a move.
        """
        before = self._frame() if back else None
        self._layout, self._origin = oriented(
            self._board, self._turns, self._flipped)
        min_x, min_y, width, height = board_box(self._layout, TILE_SIZE)
        min_x -= MARGIN
        min_y -= MARGIN
        width += 2 * MARGIN
        height += 2 * MARGIN
        self._box = (min_x, min_y, width, height)
        self._svg.setAttribute(
            'viewBox', '%.1f %.1f %.1f %.1f' % self._box)
        self._svg.style.setProperty('--aspect', '%.4f' % (width / height))
        self._points = {}
        self._shown_at = {}
        for shown, pos in self._origin.items():
            point = _point(*tile_centre(shown, TILE_SIZE))
            self._points[pos] = point
            self._shown_at[pos] = shown
            self._tiles[pos].setAttribute(
                'transform', 'translate(%s)' % point)
        self._lay_edges()
        if back:
            self._move(before, self._frame(), back)

    def _frame(self):
        """Where the drawing's ``(0, 0)`` is on screen, and its scale."""
        min_x, min_y, width, _ = self._box
        rect = self._svg.getBoundingClientRect()
        scale = rect.width / width
        return ((rect.left - scale * min_x, rect.top - scale * min_y), scale)

    def _move(self, before, after, back):
        """Draw the board where it was at ``before`` and let it go."""
        min_x, min_y, width, height = self._box
        pivot = (min_x + width / 2, min_y + height / 2)
        shift_x, shift_y, ratio = starting_shift(before, after, pivot, back)
        as_it_was, upright, rest = MOVES[back]
        style = self._group.style
        style.transformOrigin = '%.2fpx %.2fpx' % pivot
        self._svg.classList.add('placing')
        self._svg.classList.toggle('flipping', back == MIRRORED)
        style.transform = 'translate(%.2fpx, %.2fpx) scale(%.5f) %s' % (
            shift_x, shift_y, ratio, as_it_was)
        self._svg.style.setProperty('--upright', upright)
        # Reading a computed style makes the browser take the start in;
        # without it, there would be nothing to ease from.
        window.getComputedStyle(self._group).transform
        self._svg.classList.remove('placing')
        style.transform = 'translate(0px, 0px) scale(1) %s' % rest
        self._svg.style.setProperty('--upright', rest)

    def show_hints(self, game):
        """Show the hints the game has earned, mark the tiles that start
        a word and dim those no word needs."""
        stage = game.hint_stage()
        self._exits = {}
        for pos, top in self._hints.items():
            starts = game.starts(pos)
            shown = starts and stage == HINTS_STARTS
            top.textContent = str(starts) if shown else ''
            if stage == HINTS_EDGES:
                self._exits[pos] = game.exits(pos)
            classes = self._tiles[pos].classList
            classes.toggle('starts', starts > 0)
            classes.toggle('dimmed', game.is_dimmed(pos))
        self._lay_edges()

    def _lay_edges(self):
        """Put each count for a neighbour at the edge it is shown at."""
        for pos, edges in self._edges.items():
            column, row = self._shown_at[pos]
            counts = {}
            for neighbour, count in self._exits.get(pos, {}).items():
                beside_column, beside_row = self._shown_at[neighbour]
                counts[(beside_column - column, beside_row - row)] = count
            for step, text in edges.items():
                count = counts.get(step)
                text.textContent = str(count) if count else ''

    def _on_down(self, event):
        if self._pointer is not None:
            return
        if not event.isPrimary or event.button != 0:
            return
        # A moving board's tiles are not where they are drawn. Only the
        # group is asked: the letters move in step with it, and a
        # finished board's glaze sweep stays in effect on its tiles.
        if self._group.getAnimations().length:
            return
        group = event.target.closest('g.tile')
        if is_none(group):
            return
        column, row = group.getAttribute('data-pos').split(',')
        self._pointer = event.pointerId
        self._svg.setPointerCapture(self._pointer)
        # The page cannot scroll or resize mid-trace, so the mapping from
        # screen to SVG units is fetched once here, not on every move.
        matrix = self._svg.getScreenCTM().inverse()
        self._to_svg = (
            matrix.a, matrix.b, matrix.c, matrix.d, matrix.e, matrix.f)
        self._top = self._svg.getBoundingClientRect().top
        self._trace.start((int(column), int(row)))
        self._show()

    def _on_move(self, event):
        if self._pointer is None or event.pointerId != self._pointer:
            return
        screen_x = event.clientX
        screen_y = event.clientY
        armed = screen_y < self._top
        if armed != self._trace.armed:
            self._trace.set_armed(armed)
            self._readout.set_cancelling(armed)
        a, b, c, d, e, f = self._to_svg
        x = a * screen_x + c * screen_y + e
        y = b * screen_x + d * screen_y + f
        shown = tile_at(self._layout, x, y, TILE_SIZE)
        if shown is None:
            return
        pos = self._origin[shown]
        if pos == self._trace.path[-1]:
            return
        if self._trace.move_to(pos):
            self._show()

    def _on_up(self, event):
        if self._pointer is None or event.pointerId != self._pointer:
            return
        word = self._trace.finish()
        self._end()
        if word:
            self._on_submit(word)

    def _on_cancel(self, event):
        if self._pointer is None or event.pointerId != self._pointer:
            return
        self._trace.cancel()
        self._end()

    def _end(self):
        self._pointer = None
        self._readout.set_cancelling(False)
        self._show()

    def _show(self):
        """Bring the page in line with the trace, touching only changes."""
        path = list(self._trace.path)
        shown = self._shown
        same = 0
        limit = min(len(path), len(shown))
        while same < limit and path[same] == shown[same]:
            same += 1
        for pos in shown[same:]:
            self._tiles[pos].classList.remove('in-path')
        for pos in path[same:]:
            self._tiles[pos].classList.add('in-path')
        self._readout.trace(self._trace.word())
        self._line.setAttribute(
            'points', ' '.join(self._points[pos] for pos in path))
        self._shown = path

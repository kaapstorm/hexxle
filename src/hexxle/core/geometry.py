import math

from hexxle.core.board import Board

HIT_RATIO = 0.8

# Where a point of the board as now shown was before a clockwise turn,
# before a counter-clockwise one, and before a mirroring. Each is
# ``(a, b, c, d)``, taking ``(x, y)`` to
# ``(a * x + b * y, c * x + d * y)``; points are in drawing units
# measured from the board's first tile, which none of them moves.
TURNED_BACK = (0.5, math.sqrt(3) / 2, -math.sqrt(3) / 2, 0.5)
TURNED_FORWARD = (0.5, -math.sqrt(3) / 2, math.sqrt(3) / 2, 0.5)
MIRRORED = (-1, 0, 0, 1)


def tile_centre(pos, size):
    column, row = pos
    return (column * size * math.sqrt(3) / 2, row * size * 1.5)


def hex_corners(cx, cy, size):
    """Six corners of a pointy-top hexagon, first at the top, clockwise."""
    corners = []
    for index in range(6):
        angle = math.radians(-90 + 60 * index)
        corners.append(
            (cx + size * math.cos(angle), cy + size * math.sin(angle)))
    return corners


def board_box(board, size):
    """``(min_x, min_y, width, height)`` enclosing every hexagon."""
    half_width = size * math.sqrt(3) / 2
    centres = [tile_centre(pos, size) for pos in board.positions()]
    min_x = min(x for x, _ in centres) - half_width
    max_x = max(x for x, _ in centres) + half_width
    min_y = min(y for _, y in centres) - size
    max_y = max(y for _, y in centres) + size
    return (min_x, min_y, max_x - min_x, max_y - min_y)


def tile_at(board, x, y, size):
    """The tile whose centre is within the hit radius of the point."""
    radius = HIT_RATIO * size * math.sqrt(3) / 2
    for pos in board.positions():
        cx, cy = tile_centre(pos, size)
        if math.sqrt((x - cx) ** 2 + (y - cy) ** 2) <= radius:
            return pos
    return None


def turned(pos):
    """``pos`` a sixth of a turn clockwise about ``(0, 0)``.

    ``column + row`` must be even, as it is for every tile of a grid
    that has a tile at ``(0, 0)``.
    """
    column, row = pos
    return ((column - 3 * row) // 2, (column + row) // 2)


def mirrored(pos):
    """``pos`` mirrored left to right about column 0."""
    column, row = pos
    return (-column, row)


def oriented(board, turns, flipped):
    """``board`` as shown turned and mirrored, and where its tiles are from.

    The board is turned clockwise by ``turns`` sixths of a turn and
    then, if ``flipped``, mirrored left to right. Returns that board
    and, for each of its positions, the position the tile has in
    ``board``. Positions are measured from the board's first tile,
    which is shown at ``(0, 0)`` in every orientation, so some may be
    negative.
    """
    positions = board.positions()
    anchor_column, anchor_row = positions[0]
    tiles = {}
    origin = {}
    for pos in positions:
        shown = (pos[0] - anchor_column, pos[1] - anchor_row)
        for _ in range(turns):
            shown = turned(shown)
        if flipped:
            shown = mirrored(shown)
        tiles[shown] = board.letter(pos)
        origin[shown] = pos
    return Board(tiles), origin


def starting_shift(before, after, pivot, back):
    """How to show a board just placed where it was a moment ago.

    ``before`` and ``after`` are ``((x, y), scale)``: where the
    drawing's ``(0, 0)`` is on screen, and the screen pixels to a
    drawing unit, before and after the board was placed. ``back`` is
    ``TURNED_BACK`` or ``MIRRORED``. Returns ``(shift_x, shift_y,
    ratio)`` for the transform that applies ``back``, then scales by
    ``ratio``, both about ``pivot`` (in drawing units), and then shifts.
    """
    (before_x, before_y), before_scale = before
    (after_x, after_y), after_scale = after
    pivot_x, pivot_y = pivot
    a, b, c, d = back
    ratio = before_scale / after_scale
    # Where the first tile was, in the units of the drawing as it is now.
    was_x = (before_x - after_x) / after_scale
    was_y = (before_y - after_y) / after_scale
    return (
        was_x - pivot_x + ratio * (a * pivot_x + b * pivot_y),
        was_y - pivot_y + ratio * (c * pivot_x + d * pivot_y),
        ratio)

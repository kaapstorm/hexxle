import math

from hexxle.core.board import Board

HIT_RATIO = 0.8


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
    ``board``. Positions are measured from one of the board's tiles, so
    some may be negative.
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

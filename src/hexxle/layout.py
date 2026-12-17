"""Laying out a puzzle's words on a board.

The searches are plain heuristics with a time budget: a layout they do
not find may still exist, and a small layout is the best found, not
proven to be the smallest.
"""

from collections import Counter

from hexxle.core.board import NEIGHBOUR_OFFSETS, is_letter
from hexxle.core.paths import MIN_WORD_LENGTH
from hexxle.errors import HexxleError

# ``(column, row)``, on the same lattice as ``hexxle.core.board``.
Pos = tuple[int, int]


def normalise_words(words: list[str]) -> list[str]:
    """The words uppercased, without repeats, sorted."""
    for word in words:
        if not all(is_letter(char) for char in word):
            raise HexxleError('%s must contain only letters A-Z' % word)
        if len(word) < MIN_WORD_LENGTH:
            raise HexxleError('%s is shorter than %d letters'
                              % (word, MIN_WORD_LENGTH))
    return sorted({word.upper() for word in words})


def lower_bound(words: list[str]) -> int:
    """The fewest tiles that could hold every word.

    A word cannot use a tile twice, so the board needs as many tiles of
    each letter as the most times it appears in any one word.
    """
    need = Counter()
    for word in words:
        need |= Counter(word)
    return sum(need.values())


def hexagon_cells(side: int) -> list[Pos]:
    """The cells of a hexagon with ``side`` tiles along each edge."""
    if side < 2:
        raise HexxleError('a hexagon needs sides of at least 2 tiles')
    cells = []
    for row in range(2 * side - 1):
        start = abs(side - 1 - row)
        for index in range(2 * side - 1 - start):
            cells.append((start + 2 * index, row))
    return cells


def neighbours(pos: Pos) -> list[Pos]:
    """The six positions next to ``pos``, on an unbounded grid."""
    column, row = pos
    return [(column + dc, row + dr) for dc, dr in NEIGHBOUR_OFFSETS]


def render_puzzle(
    tiles: dict[Pos, str], spare: set[Pos], words: list[str],
) -> str:
    """A puzzle file: the board, with spare cells as ``_``, then words."""
    cells = set(tiles) | spare
    min_column = min(column for column, _ in cells)
    min_row = min(row for _, row in cells)
    lines = []
    for row in range(min_row, max(r for _, r in cells) + 1):
        chars = []
        for column in range(min_column, max(c for c, _ in cells) + 1):
            if (column, row) in tiles:
                chars.append(tiles[(column, row)])
            elif (column, row) in spare:
                chars.append('_')
            else:
                chars.append(' ')
        lines.append(''.join(chars).rstrip())
    return '\n'.join(lines) + '\n\n---\n' + ''.join(
        word + '\n' for word in words)

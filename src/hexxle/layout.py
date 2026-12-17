"""Laying out a puzzle's words on a board.

The searches are plain heuristics with a time budget: a layout they do
not find may still exist, and a small layout is the best found, not
proven to be the smallest.
"""

import random
import time
from collections import Counter
from collections.abc import Callable, Iterator
from itertools import islice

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


class _OutOfTime(Exception):
    pass


# The most paths ``_cheapest_paths`` offers for each number of new tiles.
# Long words have millions of paths, so the searches only ever see a
# random sample of them.
CANDIDATES = 50


def _cheapest_paths(
    word: str,
    tiles: dict[Pos, str],
    starts: list[Pos],
    usable: Callable[[Pos], bool],
    max_new: int,
    rng: random.Random,
    deadline: float,
) -> Iterator[tuple[int, list[Pos]]]:
    """``(new tiles, path)`` pairs spelling ``word``, fewest new first.

    A path may cross a placed tile whose letter matches, or an empty
    cell that is ``usable``; it never uses a cell twice, and adds at most
    ``max_new`` tiles. At most ``CANDIDATES`` paths are offered for each
    number of new tiles, from a random start and in a random order.
    """
    starts = list(starts)
    rng.shuffle(starts)
    for budget in range(max_new + 1):
        found = _paths_adding(word, tiles, starts, usable, budget, rng,
                              deadline)
        for path in islice(found, CANDIDATES):
            yield budget, path


def _paths_adding(
    word: str,
    tiles: dict[Pos, str],
    starts: list[Pos],
    usable: Callable[[Pos], bool],
    budget: int,
    rng: random.Random,
    deadline: float,
) -> Iterator[list[Pos]]:
    """Paths spelling ``word`` that add exactly ``budget`` new tiles."""
    # reusable[i]: the most letters of word[i:] that placed tiles could
    # supply. The rest need new tiles, which prunes hopeless paths early.
    on_board = Counter(tiles.values())
    reusable = [sum((Counter(word[i:]) & on_board).values())
                for i in range(len(word) + 1)]

    def extend(path: list[Pos], new: int) -> Iterator[list[Pos]]:
        if time.monotonic() > deadline:
            raise _OutOfTime
        done = len(path)
        if new + len(word) - done - reusable[done] > budget:
            return
        if done == len(word):
            if new == budget:
                yield list(path)
            return
        steps = neighbours(path[-1])
        rng.shuffle(steps)
        for pos in steps:
            if pos not in path:
                yield from try_cell(path, pos, new)

    def try_cell(path: list[Pos], pos: Pos, new: int) -> Iterator[list[Pos]]:
        letter = tiles.get(pos)
        if letter is None:
            if new < budget and usable(pos):
                path.append(pos)
                yield from extend(path, new + 1)
                path.pop()
        elif letter == word[len(path)]:
            path.append(pos)
            yield from extend(path, new)
            path.pop()

    for pos in starts:
        yield from try_cell([], pos, 0)


def _place(
    tiles: dict[Pos, str], word: str, path: list[Pos],
) -> dict[Pos, str]:
    placed = dict(tiles)
    placed.update(zip(path, word))
    return placed


def _longest_first(words: list[str], rng: random.Random) -> list[str]:
    shuffled = list(words)
    rng.shuffle(shuffled)
    return sorted(shuffled, key=len, reverse=True)


def layout_hexagon(
    words: list[str], side: int, rng: random.Random, seconds: float,
) -> dict[Pos, str] | None:
    """Tiles that hold every word in a hexagon, or ``None``.

    ``None`` means the search ran out of time or of choices.
    """
    cells = hexagon_cells(side)
    needed = lower_bound(words)
    if needed > len(cells):
        raise HexxleError(
            'these words need at least %d tiles; a hexagon of side %d has '
            '%d' % (needed, side, len(cells)))
    inside = set(cells)
    deadline = time.monotonic() + seconds

    def search(tiles: dict[Pos, str], todo: list[str]) -> dict | None:
        if not todo:
            return tiles
        word = todo[0]
        room = len(cells) - len(tiles)
        options = _cheapest_paths(word, tiles, cells, inside.__contains__,
                                  room, rng, deadline)
        for _, path in options:
            found = search(_place(tiles, word, path), todo[1:])
            if found is not None:
                return found
        return None

    try:
        return search({}, _longest_first(words, rng))
    except _OutOfTime:
        return None


# Improvement steps without a smaller layout before ``layout_min_tiles``
# starts again from a fresh greedy layout.
PATIENCE = 500


def layout_min_tiles(
    words: list[str], rng: random.Random, seconds: float,
) -> dict[Pos, str]:
    """The layout with the fewest tiles found in ``seconds``.

    Each round builds a layout greedily, then repeatedly takes out a few
    words and puts them back, keeping the change unless it adds tiles.
    The first layout is always finished, however long it takes.
    """
    target = lower_bound(words)
    deadline = time.monotonic() + seconds
    best = None
    try:
        while best is None or len(best) > target:
            paths = {}
            for word in _longest_first(words, rng):
                _insert(paths, word, rng,
                        deadline if best else float('inf'))
            size = len(_tiles(paths))
            if best is None or size < len(best):
                best = _tiles(paths)
            stale = 0
            while stale < PATIENCE and len(best) > target:
                trial = dict(paths)
                removed = rng.sample(words, rng.randint(1, min(3, len(words))))
                for word in removed:
                    del trial[word]
                for word in removed:
                    _insert(trial, word, rng, deadline)
                trial_tiles = _tiles(trial)
                stale += 1
                if len(trial_tiles) <= size and _connected(trial_tiles):
                    paths, size = trial, len(trial_tiles)
                if size < len(best):
                    best = _tiles(paths)
                    stale = 0
    except _OutOfTime:
        pass
    return best


def _tiles(paths: dict[str, list[Pos]]) -> dict[Pos, str]:
    tiles = {}
    for word, path in paths.items():
        tiles.update(zip(path, word))
    return tiles


def _insert(
    paths: dict[str, list[Pos]],
    word: str,
    rng: random.Random,
    deadline: float,
) -> None:
    """Add ``word`` to ``paths`` along a path that adds fewest tiles.

    New tiles grow from the edge of the board, never apart from it.
    """
    tiles = _tiles(paths)
    if tiles:
        edge = {pos for tile in tiles for pos in neighbours(tile)}
        starts = list(tiles) + list(edge - set(tiles))
    else:
        starts = [(0, 0)]
    options = []
    for new, path in _cheapest_paths(word, tiles, starts, lambda pos: True,
                                     len(word), rng, deadline):
        if options and new > options[0][0]:
            break
        options.append((new, path))
    paths[word] = rng.choice(options)[1]


def _connected(tiles: dict[Pos, str]) -> bool:
    """Whether every tile can be reached from every other."""
    start = next(iter(tiles))
    seen = {start}
    todo = [start]
    while todo:
        for pos in neighbours(todo.pop()):
            if pos in tiles and pos not in seen:
                seen.add(pos)
                todo.append(pos)
    return len(seen) == len(tiles)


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

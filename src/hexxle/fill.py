"""Choosing letters for a board's ``_`` tiles."""

import random
import time

from hexxle.core.board import parse_board
from hexxle.core.paths import find_words

LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'


def fill_text(
    text: str, dictionary: set[str], rng: random.Random, seconds: float,
) -> str:
    """``text`` with each ``_`` on its board replaced by a letter.

    The letters are those that put the most dictionary words on the board
    that the search found in ``seconds``: hill-climbing one tile at a
    time, restarting from random letters while there is time. Nothing
    else in ``text`` changes.
    """
    lines = text.split('\n')
    board_end = next(
        (index for index, line in enumerate(lines)
         if line.startswith('---')),
        len(lines))
    board_lines = lines[:board_end]
    parse_board(board_lines)
    gaps = [(row, column)
            for row, line in enumerate(board_lines)
            for column, char in enumerate(line) if char == '_']
    if not gaps:
        return text
    words = _possible_words(board_lines, len(gaps), dictionary)

    def filled(letters: list[str]) -> list[str]:
        rows = [list(line) for line in board_lines]
        for (row, column), letter in zip(gaps, letters):
            rows[row][column] = letter
        return [''.join(row) for row in rows]

    def score(letters: list[str]) -> int:
        return len(find_words(parse_board(filled(letters)), words))

    deadline = time.monotonic() + seconds
    best, best_score = None, -1
    while best is None or time.monotonic() < deadline:
        letters = [rng.choice(LETTERS) for _ in gaps]
        current = score(letters)
        improved = True
        while improved and time.monotonic() < deadline:
            improved = False
            for index in range(len(gaps)):
                for letter in LETTERS:
                    trial = letters[:index] + [letter] + letters[index + 1:]
                    trial_score = score(trial)
                    if trial_score > current:
                        letters, current = trial, trial_score
                        improved = True
        if current > best_score:
            best, best_score = letters, current
    return '\n'.join(filled(best) + lines[board_end:])


def _possible_words(
    board_lines: list[str], gap_count: int, dictionary: set[str],
) -> set[str]:
    """The words that some choice of gap letters could put on the board.

    Scoring against these instead of the whole dictionary is much faster.
    """
    fixed = {char.upper() for line in board_lines for char in line
             if char not in ' _'}
    return {word for word in dictionary
            if len(set(word) - fixed) <= gap_count}

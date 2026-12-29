"""Where the test fixture files are."""

from hexxle.repo import REPO

FIXTURES = REPO / 'tests' / 'fixtures'
# A directory of good puzzles, the newest being the example puzzle.
PUZZLES = FIXTURES / 'puzzles'
# A directory whose only puzzle does not parse.
BROKEN_PUZZLES = FIXTURES / 'broken'
# Puzzles with enough words for every stage of the hints.
HINT_PUZZLES = FIXTURES / 'hints'
# A puzzle with a long list of words to find.
LONG_PUZZLES = FIXTURES / 'long'
EXAMPLE_PATH = PUZZLES / '2026-11-20.txt'
WORDS_PATH = FIXTURES / 'words'

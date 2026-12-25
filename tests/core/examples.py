"""The example puzzle, shared by the tests.

``tests/fixtures/puzzles/2026-11-20.txt`` holds the same text (checked
by ``tests/tool/test_fixtures.py``).
"""

EXAMPLE = """\
 T A U
S C X L
 S E I
E D C N

---
EXACT
TAXI

--- bonus
LUXE
"""

# Puzzles of four, five and eight words, for the hints that come by
# stages. ``tests/fixtures/hints/`` holds the first two as files.
FOUR_WORDS = """\
 E A
N G M
 T A

---
GENT
MAGE

AGENT

MAGENTA \U0001f7e3
"""
FIVE_WORDS = """\
 E C
E N A
 F I

---
ACNE
CANE
FINE

FENCE

FIANCEE \U0001f495
"""
EIGHT_WORDS = """\
 T E
I N R
 W Y

---
RENT
TINE
TINY
WINE

INTER

WINERY
WINTER \u2744\ufe0f

WINTERY \u2744\ufe0f

--- bonus
NITE
TERN
NITER
"""
TILE_COUNT = 14

# One path through the example board for each word, as tile positions.
PATHS = {
    'EXACT': [(3, 2), (4, 1), (3, 0), (2, 1), (1, 0)],
    'TAXI': [(1, 0), (3, 0), (4, 1), (5, 2)],
    'LUXE': [(6, 1), (5, 0), (4, 1), (3, 2)],
    'ACED': [(3, 0), (2, 1), (3, 2), (2, 3)],
    'TAX': [(1, 0), (3, 0), (4, 1)],
}

from testsweet import params, test

from tests.core.examples import EXAMPLE, FIVE_WORDS, FOUR_WORDS
from tests.fixture_paths import EXAMPLE_PATH, HINT_PUZZLES


@test
@params([
    (EXAMPLE_PATH, EXAMPLE),
    (HINT_PUZZLES / '2026-12-04_express.txt', FOUR_WORDS),
    (HINT_PUZZLES / '2026-12-06_express.txt', FIVE_WORDS),
])
def a_fixture_file_is_its_example_puzzle(path, example):
    text = path.read_text(encoding='utf-8')
    assert text == example

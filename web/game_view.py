"""Show the game's state around the board: title, outcome, progress and
the words found so far.

All rules live in ``hexxle.core.game.Game``; this module only renders
what it reports. A word's outcome goes to the ``Readout`` above the
board.
"""

from pyscript import document

from dom import element
from hexxle.core.game import (
    ALREADY,
    BONUS,
    FOUND,
    NOT_A_WORD,
    SINGLE_LETTER,
    TOO_SHORT,
)
from hexxle.core.puzzle import describe_identifier

# What is said beneath a word about each outcome.
MESSAGES = {
    TOO_SHORT: 'is too short',
    FOUND: 'found!',
    BONUS: 'is a bonus word!',
    ALREADY: 'already found',
    NOT_A_WORD: 'is not in this puzzle',
}
COMPLETE_MESSAGE = 'found! Puzzle complete!'


class GameView:
    def __init__(self, readout):
        self._game = None
        self._readout = readout
        self._progress = document.querySelector('#progress')
        self._found = document.querySelector('#found')
        self._title = document.querySelector('#title')

    def show(self, game, ident):
        """Show ``game``, the puzzle ``ident``, in place of any other."""
        self._game = game
        date, label = describe_identifier(ident)
        title = date
        if label:
            title = '%s · %s' % (date, label)
        self._title.textContent = title
        # A word or a message about the last puzzle goes at once.
        self._readout.clear()
        self.refresh()

    def show_outcome(self, outcome, word):
        """Say what became of ``word``; a single letter gets no message."""
        if outcome == SINGLE_LETTER:
            return
        text = MESSAGES[outcome]
        if outcome == FOUND and self._game.is_complete():
            text = COMPLETE_MESSAGE
        shown = word
        emoji = self._game.puzzle.emoji.get(word)
        if emoji:
            shown = '%s %s' % (word, emoji)
        self._readout.show(shown, text, outcome)

    def refresh(self):
        """Redraw progress, the found words and completion."""
        found, total, bonus = self._game.progress()
        progress = '%d of %d words' % (found, total)
        if bonus:
            progress += ' · %d bonus' % bonus
        self._progress.textContent = progress

        sections = []
        for length, words in self._game.found_groups():
            sections.append(
                self._section(str(length), '%d letters' % length, words))
        bonus_words = self._game.found_bonus()
        if bonus_words:
            sections.append(self._section('bonus', 'Bonus', bonus_words))
        self._found.replaceChildren(*sections)

        document.body.classList.toggle('complete', self._game.is_complete())

    def _section(self, group, heading, words):
        section = element('section')
        section.dataset.group = group
        section.appendChild(element('h2', heading))
        items = element('ul')
        for word in words:
            items.appendChild(element('li', word))
        section.appendChild(items)
        return section

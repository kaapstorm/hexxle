"""Show the game's state around the board: title, outcome, progress and
the words found so far.

All rules live in ``hexxle.core.game.Game``; this module only renders
what it reports.
"""

from pyscript import document, window
from pyscript.ffi import create_proxy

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

# Each is formatted with the submitted word and the emoji the puzzle
# gives it, which is '' for most words.
MESSAGES = {
    TOO_SHORT: '{word} is too short',
    FOUND: 'Found {word}! {emoji}',
    BONUS: '{word} is a bonus word! {emoji}',
    ALREADY: 'Already found {word}',
    NOT_A_WORD: '{word} is not in this puzzle',
}
COMPLETE_MESSAGE = 'Found {word}. {emoji} Puzzle complete!'
# A message shows for MESSAGE_MS, then fades for FADE_MS, which matches
# the transition on ``#message.fading`` in style.css.
MESSAGE_MS = 1800
FADE_MS = 400
FADING = 'fading'


class GameView:
    def __init__(self):
        self._game = None
        self._message = document.querySelector('#message')
        self._fade_proxy = create_proxy(self._fade_message)
        self._clear_proxy = create_proxy(self._clear_message)
        # Messages shown and not yet due to be cleared.
        self._pending = 0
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
        # A message about the last puzzle goes at once. Its timers
        # still run, and ``_pending`` still counts them.
        self._empty_message()
        self.refresh()

    def show_outcome(self, outcome, word):
        """Say what became of ``word``; a single letter gets no message."""
        if outcome == SINGLE_LETTER:
            return
        text = MESSAGES[outcome]
        if outcome == FOUND and self._game.is_complete():
            text = COMPLETE_MESSAGE
        emoji = self._game.puzzle.emoji.get(word, '')
        text = text.format(word=word, emoji=emoji)
        # Without an emoji, its place leaves a spare space.
        self.show_message(' '.join(text.split()), outcome)

    def show_message(self, text, kind):
        """Show ``text`` until it fades out; ``kind`` picks its style."""
        self._message.dataset.outcome = kind
        self._message.textContent = text
        self._message.classList.remove(FADING)
        self._pending += 1
        window.setTimeout(self._fade_proxy, MESSAGE_MS)
        window.setTimeout(self._clear_proxy, MESSAGE_MS + FADE_MS)

    # Only the newest message's timers fade and clear, so that a message
    # which replaced another gets its full time.

    def _fade_message(self, *_args):
        if self._pending == 1:
            self._message.classList.add(FADING)

    def _clear_message(self, *_args):
        self._pending -= 1
        if self._pending:
            return
        self._empty_message()

    def _empty_message(self):
        self._message.classList.remove(FADING)
        self._message.removeAttribute('data-outcome')
        self._message.textContent = ''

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

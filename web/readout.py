"""The two lines above the board: a word, and a message beneath it.

While a word is traced, ``#word`` spells it and ``#message`` is empty.
When the trace ends, the word stays and the message says what became of
it; then both fade and are cleared. A message with no word, such as
"Copied to clipboard", shows with the word line empty.
"""

from pyscript import document, window
from pyscript.ffi import create_proxy

# A message shows for MESSAGE_MS, then fades for FADE_MS, which matches
# the transition on ``#readout.fading`` in style.css.
MESSAGE_MS = 2800
FADE_MS = 400
FADING = 'fading'
CANCELLING = 'cancelling'


class Readout:
    def __init__(self):
        self._readout = document.querySelector('#readout')
        self._word = document.querySelector('#word')
        self._message = document.querySelector('#message')
        self._fade_proxy = create_proxy(self._fade)
        self._expire_proxy = create_proxy(self._expire)
        # Messages shown whose timers have not yet run out.
        self._pending = 0
        # Whether a message is on screen. A trace takes a message off
        # before its timers run out, and they must then leave the
        # letters being traced alone.
        self._showing = False

    def trace(self, word):
        """Spell ``word``, the letters traced so far; ``''`` for none.

        This runs on every pointer move that changes the trace.
        """
        if self._showing:
            self._empty_message()
        self._word.textContent = word

    def set_cancelling(self, flag):
        """Mark the word as about to be dropped, or not."""
        self._word.classList.toggle(CANCELLING, flag)

    def show(self, word, text, kind):
        """Show ``text`` beneath ``word`` until both fade out.

        ``word`` is ``''`` for a message about no word. ``kind`` picks
        the message's style.
        """
        self._word.textContent = word
        self._message.dataset.outcome = kind
        self._message.textContent = text
        self._readout.classList.remove(FADING)
        self._showing = True
        self._pending += 1
        window.setTimeout(self._fade_proxy, MESSAGE_MS)
        window.setTimeout(self._expire_proxy, MESSAGE_MS + FADE_MS)

    def show_message(self, text, kind):
        """Show ``text``, a message about no word."""
        self.show('', text, kind)

    def clear(self):
        """Empty both lines at once."""
        self._empty_message()
        self._word.textContent = ''

    def _empty_message(self):
        self._showing = False
        self._readout.classList.remove(FADING)
        self._message.removeAttribute('data-outcome')
        self._message.textContent = ''

    # Only the newest message's timers fade and clear, so that a message
    # which replaced another gets its full time.

    def _fade(self, *_args):
        if self._pending == 1 and self._showing:
            self._readout.classList.add(FADING)

    def _expire(self, *_args):
        self._pending -= 1
        if self._pending == 0 and self._showing:
            self.clear()

"""The puzzles list: a link to each puzzle with the player's progress.

``button#show-puzzles`` toggles ``nav#puzzles``. Every piece of text
comes from the index or from storage, so it goes into the page with
``textContent`` only.

A plain click on a link is taken over and reported, so that the puzzle
can be shown without loading the page again. The links keep their
``href``, and any other click (with a modifier key, or another button)
is left to the browser, so a puzzle can still be opened in a new tab.
"""

from pyscript import document
from pyscript.ffi import create_proxy, is_none

import store
from dom import element
from hexxle.core.puzzle import describe_identifier


class PuzzleList:
    def __init__(self, index, current, on_choose):
        """List the identifiers in ``index``, in the order given.

        ``current`` is the identifier being played, or ``None``.
        ``on_choose(ident)`` is called when the player picks a puzzle.
        """
        self._index = index
        self._current = current
        self._on_choose = on_choose
        self._button = document.querySelector('#show-puzzles')
        self._nav = document.querySelector('#puzzles')
        self._toggle_proxy = create_proxy(self._toggle)
        self._button.addEventListener('click', self._toggle_proxy)
        # One listener on the list: its links are made afresh each time
        # it opens.
        self._choose_proxy = create_proxy(self._choose)
        self._nav.addEventListener('click', self._choose_proxy)
        self._button.hidden = False

    def set_current(self, ident):
        """Mark ``ident`` as the puzzle being played; ``None`` for none."""
        self._current = ident
        if not self._nav.hidden:
            self._render()

    def _toggle(self, event):
        if self._nav.hidden:
            # Read progress afresh: it changes as the player finds words.
            self._render()
            self._set_open(True)
        else:
            self._set_open(False)

    def _set_open(self, is_open):
        self._nav.hidden = not is_open
        self._button.setAttribute(
            'aria-expanded', 'true' if is_open else 'false')

    def _choose(self, event):
        link = event.target.closest('a')
        if is_none(link):
            return
        if event.button != 0:
            return
        if (event.ctrlKey or event.metaKey or event.shiftKey
                or event.altKey):
            return
        event.preventDefault()
        self._set_open(False)
        self._on_choose(link.dataset.ident)

    def _render(self):
        items = element('ul')
        for ident in self._index:
            item = element('li')
            item.appendChild(self._link(ident))
            items.appendChild(item)
        self._nav.replaceChildren(items)

    def _link(self, ident):
        link = element('a')
        link.setAttribute('href', '?p=' + ident)
        link.dataset.ident = ident
        if ident == self._current:
            link.setAttribute('aria-current', 'page')
        date, label = describe_identifier(ident)
        link.appendChild(element('span', date, 'date'))
        if label:
            link.appendChild(element('span', label, 'label'))
        summary = store.summary(ident)
        if summary is not None:
            link.appendChild(
                element('span', '%d of %d' % summary, 'count'))
        return link

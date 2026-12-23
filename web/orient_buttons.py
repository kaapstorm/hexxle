"""The Rotate and Flip buttons, which turn and mirror the board.

``div#orient`` holds ``button#rotate`` and ``button#flip``. It is
hidden until there is a board to turn.
"""

from pyscript import document
from pyscript.ffi import create_proxy


class OrientButtons:
    def __init__(self, on_rotate, on_flip):
        """``on_rotate()`` and ``on_flip()`` are called on a press."""
        self._on_rotate = on_rotate
        self._on_flip = on_flip
        self._group = document.querySelector('#orient')
        self._rotate_proxy = create_proxy(self._rotate)
        self._flip_proxy = create_proxy(self._flip)
        document.querySelector('#rotate').addEventListener(
            'click', self._rotate_proxy)
        document.querySelector('#flip').addEventListener(
            'click', self._flip_proxy)

    def show(self):
        """Show the buttons: there is a board now."""
        self._group.hidden = False

    def _rotate(self, event):
        self._on_rotate()

    def _flip(self, event):
        self._on_flip()

"""The Rotate and Flip buttons, which turn and mirror the board.

``div#orient`` holds ``button#rotate-left``, ``button#flip`` and
``button#rotate-right``. It is hidden until there is a board to turn.
"""

from pyscript import document
from pyscript.ffi import create_proxy


class OrientButtons:
    def __init__(self, on_rotate_left, on_flip, on_rotate_right):
        """Each is called with nothing on a press of its button."""
        self._group = document.querySelector('#orient')
        # Kept, so that the proxies are not collected.
        self._proxies = []
        for selector, on_press in (
            ('#rotate-left', on_rotate_left),
            ('#flip', on_flip),
            ('#rotate-right', on_rotate_right),
        ):
            proxy = create_proxy(lambda event, on_press=on_press: on_press())
            self._proxies.append(proxy)
            document.querySelector(selector).addEventListener('click', proxy)

    def show(self):
        """Show the buttons: there is a board now."""
        self._group.hidden = False

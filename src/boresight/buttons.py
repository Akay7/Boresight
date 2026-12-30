"""A gun's buttons beside its trigger: what they do, and holding it.

The gun only says which button went down or up. What that does comes
from the server's settings (`[buttons]`), so a client can press no more
than the PC's owner chose, and changing it never touches the gun.

`ButtonActions` is the server's: each button's action, and one hold per
action, shared by every session. `SessionButtons` is one session's: which
of its buttons are down, and how often each was pressed.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from boresight.inject import ActionHold, CursorBackend, KeyboardBackend
from boresight.keys import NONE, RIGHT_CLICK
from boresight.settings import ButtonOptions

logger = logging.getLogger("boresight")

BUTTONS = ("a", "b")


class ButtonActions:
    def __init__(
        self,
        options: ButtonOptions,
        cursor: CursorBackend,
        keyboard_factory: Callable[[], KeyboardBackend],
    ) -> None:
        self.actions = {name: getattr(options, name) for name in BUTTONS}
        self._keyboard: KeyboardBackend | None = None
        # Only for a button that needs it: a virtual keyboard that
        # presses nothing is one more device on the desktop for nothing.
        if any(action not in (NONE, RIGHT_CLICK) for action in self.actions.values()):
            self._keyboard = keyboard_factory()
        self.holds = {
            action: self._hold(action, cursor) for action in self.actions.values()
        }

    def _hold(self, action: str, cursor: CursorBackend) -> ActionHold:
        if action == NONE:
            # Held like any other, so its presses count like any other's:
            # that is how a button's wiring is tested.
            return ActionHold(lambda: None, lambda: None)
        if action == RIGHT_CLICK:
            return ActionHold(
                lambda: cursor.press_right(), lambda: cursor.release_right()
            )
        keyboard = self._keyboard
        return ActionHold(
            lambda: keyboard.press(action), lambda: keyboard.release(action)
        )

    @property
    def right_held(self) -> bool:
        hold = self.holds.get(RIGHT_CLICK)
        return hold is not None and hold.active

    def log(self) -> None:
        logger.info(
            "gun buttons: %s",
            ", ".join(f"{name.upper()} is {do}" for name, do in self.actions.items()),
        )

    def close(self) -> None:
        if self._keyboard is not None:
            self._keyboard.close()


class SessionButtons:
    def __init__(self, actions: ButtonActions, counts: dict[str, int]) -> None:
        self._actions = actions
        self._counts = counts
        # Who holds an action is this session's *button*, not the
        # session: two of them on one key must not release each other.
        self._owners = {name: object() for name in BUTTONS}

    @property
    def right_held(self) -> bool:
        """Whether any session holds the right mouse button."""
        return self._actions.right_held

    def is_right_click(self, name: str) -> bool:
        return self._actions.actions[name] == RIGHT_CLICK

    def _hold(self, name: str) -> ActionHold:
        return self._actions.holds[self._actions.actions[name]]

    def holds(self, name: str) -> bool:
        return self._hold(name).holds(self._owners[name])

    def press(self, name: str) -> None:
        if self._hold(name).acquire(self._owners[name]):
            self._counts[name] += 1

    def release(self, name: str) -> bool:
        return self._hold(name).release(self._owners[name])

    def release_all(self) -> bool:
        """Let go of everything. False if nothing was held."""
        return any([self.release(name) for name in BUTTONS])

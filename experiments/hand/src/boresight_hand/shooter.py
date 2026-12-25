"""The aim and the shots, on a real cursor."""

from __future__ import annotations

from collections import deque

from boresight.inject import CursorBackend
from boresight.pipeline import EDGE_MARGIN

Point = tuple[float, float]


class Shooter:
    """Moves the cursor with the aim, and clicks where the player aimed when
    the shot began.

    A shout is recognised a few frames after it starts, and by then the hand
    may be on its way to the next target. So the last second of aim is kept,
    and a shot goes back to its own moment.

    Call `aimed` for every camera frame, with or without a hand: it also
    ends the click. All calls come from one thread.

    A trigger that can be held uses `press` and `release` instead of `fire`:
    the button then stays down and the cursor goes on following the aim.
    """

    # Long enough for a game that reads the button once a frame, at 30 fps.
    HOLD_S = 0.06
    # How far from an aim in time a shot may be and still use it.
    NEAR_S = 0.2
    KEEP_S = 1.0

    def __init__(self, cursor: CursorBackend) -> None:
        self._cursor = cursor
        self._aims: deque[tuple[float, Point]] = deque()
        self._release_at: float | None = None
        self._held = False

    def aimed(self, t: float, aim: Point | None) -> None:
        if self._release_at is not None:
            if t < self._release_at:
                # The click stays where it was made; the aim is only noted.
                if aim is not None:
                    self._aims.append((t, aim))
                return
            self._cursor.release()
            self._release_at = None
        if aim is not None:
            # Off the very edge, where desktops start gestures.
            x, y = (min(1 - EDGE_MARGIN, max(EDGE_MARGIN, v)) for v in aim)
            aim = (x, y)
        while self._aims and t - self._aims[0][0] > self.KEEP_S:
            self._aims.popleft()
        if aim is not None:
            self._aims.append((t, aim))
            self._cursor.move_absolute(*aim)
        elif not self._aims or t - self._aims[-1][0] > self.NEAR_S:
            # A button held with no aim would shoot at the old place.
            self.release()
            self._cursor.idle()

    def fire(self, began: float, now: float) -> Point | None:
        """Click where the aim was at `began`. The point, or None when
        nothing was aimed then, the last click is not over, or the button is
        held."""
        if self._release_at is not None or self._held:
            return None
        if (aim := self._aim_at(began)) is None:
            return None
        self._cursor.move_absolute(*aim)
        self._cursor.press()
        self._release_at = now + self.HOLD_S
        return aim

    def press(self, now: float) -> Point | None:
        """Button down at the aim, until `release` or until the aim is lost.
        The point, or None when nothing is aimed or the button is held."""
        if self._held or (aim := self._aim_at(now)) is None:
            return None
        if self._release_at is not None:
            # A click from another trigger is not over: end it first.
            self._cursor.release()
            self._release_at = None
        self._cursor.move_absolute(*aim)
        self._cursor.press()
        self._held = True
        return aim

    def release(self) -> None:
        """Button up, if `press` put it down."""
        if self._held:
            self._cursor.release()
            self._held = False

    def _aim_at(self, moment: float) -> Point | None:
        if not self._aims:
            return None
        t, aim = min(self._aims, key=lambda entry: abs(entry[0] - moment))
        return aim if abs(t - moment) <= self.NEAR_S else None

    def close(self) -> None:
        """Never leaves the button down."""
        self._cursor.release()
        self._cursor.idle()
        self._release_at = None
        self._held = False
        if (close := getattr(self._cursor, "close", None)) is not None:
            close()

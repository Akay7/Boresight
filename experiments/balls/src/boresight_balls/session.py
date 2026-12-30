"""What the player goes through: calibrate from two places, check the aim
blind from two places, then aim freely.

Nothing here knows about Qt or the webcam. Pictures come in through `update`
and pulls of any trigger through `pull`.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum

import numpy as np
from boresight.one_euro import OneEuroFilter
from boresight_hand.aim import CALIBRATION_TARGETS, CHECK_TARGETS, Accuracy

from boresight_balls.calibration import (
    CalibrationError,
    Point,
    Rig,
    Shot,
    TooClose,
    calibrate,
    distance_notes,
)
from boresight_balls.gun import Gun, listed
from boresight_balls.pose import Pose, Seen


class Phase(Enum):
    FIRST = "first"  # calibration targets from the first place
    MOVE = "move"
    SECOND = "second"  # the same targets from the second
    CHECK = "check"
    ASIDE = "aside"
    CHECK_ASIDE = "check aside"
    FREE = "free"


@dataclass(frozen=True)
class _Moment:
    t: float
    seen: Seen
    pose: Pose | None
    raw: Point | None  # the aim before smoothing
    aim: Point | None


class Session:
    # A shot is measured over this long before the trigger, so that the pull
    # itself does not move it.
    STEADY_S = 0.5
    LEAST = 0.6  # share of that time each ball has to be seen
    MOST_MOVED_PX = 14.0  # in that time; more is not aiming
    NEAR_S = 0.2  # how far from the pull an aim still counts
    KEEP_S = 1.5
    # How far to walk, in mm. The fit needs a little less than the player is
    # asked for.
    SECOND_PLACE_MM = 350.0
    ASIDE_MM = 250.0

    def __init__(
        self,
        gun: Gun,
        screen_mm: Point,
        picture: tuple[int, int],
        check: bool = True,
    ) -> None:
        """Without `check`, aiming starts right after the calibration."""
        self._gun = gun
        self._screen = np.array(screen_mm)
        self._picture = picture
        self._check = check
        self.restart()

    def restart(self) -> None:
        self.phase = Phase.FIRST
        self.rig: Rig | None = None
        self.aim: Point | None = None
        self.report: list[Accuracy] = []
        self.notes: tuple[str, ...] = ()
        self.problem = ""
        self.moved_mm = 0.0
        self._from: np.ndarray | None = None  # where the player stood before
        self._places: tuple[list[Shot], list[Shot]] = ([], [])
        self._stood: list[np.ndarray] = []
        self._misses: list[tuple[float, float]] = []  # miss and jitter, mm
        self._recent: deque[_Moment] = deque()
        self._filter = OneEuroFilter()

    @property
    def target(self) -> Point | None:
        if self.phase is Phase.FIRST:
            return CALIBRATION_TARGETS[len(self._places[0])]
        if self.phase is Phase.SECOND:
            return CALIBRATION_TARGETS[len(self._places[1])]
        if self.phase in (Phase.CHECK, Phase.CHECK_ASIDE):
            return CHECK_TARGETS[len(self._misses)]
        return None

    @property
    def shots_left(self) -> int:
        """In this round."""
        if self.phase is Phase.FIRST:
            return len(CALIBRATION_TARGETS) - len(self._places[0])
        if self.phase is Phase.SECOND:
            return len(CALIBRATION_TARGETS) - len(self._places[1])
        if self.phase in (Phase.CHECK, Phase.CHECK_ASIDE):
            return len(CHECK_TARGETS) - len(self._misses)
        return 0

    @property
    def asks_to_move(self) -> float | None:
        """How far, in mm, while the player should walk."""
        return {
            Phase.MOVE: self.SECOND_PLACE_MM,
            Phase.ASIDE: self.ASIDE_MM,
        }.get(self.phase)

    def update(self, t: float, seen: Seen, pose: Pose | None) -> None:
        """One picture."""
        raw = self.rig.aim(pose) if self.rig is not None and pose is not None else None
        self.aim = self._filter.apply(raw, t=t) if raw is not None else None
        self._recent.append(_Moment(t, seen, pose, raw, self.aim))
        while t - self._recent[0].t > self.KEEP_S:
            self._recent.popleft()
        if self._from is not None and pose is not None:
            self.moved_mm = float(np.linalg.norm(pose.at - self._from))

    def pull(self, began: float) -> bool:
        """The trigger, pulled at `began`. Whether it counted; if not,
        `problem` says why. Free aiming does not need this."""
        self.problem = ""
        if self.phase is Phase.FREE:
            return False
        steady = [m for m in self._recent if 0 <= began - m.t <= self.STEADY_S]
        if (problem := self._unsteady(steady)) is not None:
            self.problem = problem
            return False
        if (wanted := self.asks_to_move) is not None:
            if self.moved_mm < wanted:
                self.problem = "Move a little further, then shoot."
                return False
            # This pull only says "ready".
            self._from = None
            self._stood = []
            going = {Phase.MOVE: Phase.SECOND, Phase.ASIDE: Phase.CHECK_ASIDE}
            self.phase = going[self.phase]
            return True

        self._stood.append(np.median([m.pose.at for m in steady if m.pose], axis=0))
        if self.phase in (Phase.FIRST, Phase.SECOND):
            shots = self._places[0 if self.phase is Phase.FIRST else 1]
            shots.append(Shot(self.target, _mean(steady)))
            if len(shots) == len(CALIBRATION_TARGETS):
                self._calibrated()
        else:
            self._measure(steady, began)
        return True

    def _unsteady(self, steady: list[_Moment]) -> str | None:
        """What is wrong with these pictures for a measurement, if anything."""
        if not steady:
            return "The shot came before the gun was seen. Shoot again."
        share = np.mean([m.seen.there for m in steady], axis=0)
        hidden = [
            name
            for name, seen in zip(self._gun.names, share, strict=True)
            if seen < self.LEAST
        ]
        if len(self._gun.names) - len(hidden) < 3:
            balls = "ball was" if len(hidden) == 1 else "balls were"
            return f"The {listed(hidden)} {balls} hidden. Shoot again."
        if np.mean([m.pose is not None for m in steady]) < self.LEAST:
            return "The balls did not fit the gun. Shoot again."
        if steady[-1].t - steady[0].t < self.STEADY_S / 2:
            return "That was too quick. Aim for a moment, then shoot."
        muzzle = [m.seen.uv[m.seen.there].mean(axis=0) for m in steady if m.pose]
        if np.ptp(muzzle, axis=0).max() > self.MOST_MOVED_PX:
            return "The gun was moving. Hold it still, then shoot."
        return None

    def _calibrated(self) -> None:
        if self.phase is Phase.FIRST:
            self._from = np.mean(self._stood, axis=0)
            self.moved_mm = 0.0
            self.phase = Phase.MOVE
            return
        try:
            rig = calibrate(self._gun, self._places, tuple(self._screen), self._picture)
        except TooClose as error:
            first = self._places[0]
            self._places = (first, [])
            self._stood = []
            self.problem = f"{error} Step further and shoot these targets again."
            return
        except CalibrationError as error:
            self.restart()
            self.problem = f"{error} Starting again."
            return
        self.rig = rig
        self.notes = distance_notes(self._gun, rig)
        self._recent.clear()  # those have no aim
        self._stood = []
        self.phase = Phase.CHECK if self._check else Phase.FREE

    def _measure(self, steady: list[_Moment], began: float) -> None:
        aimed = [m for m in steady if m.aim is not None]
        if not aimed or abs(aimed[-1].t - began) > self.NEAR_S:
            self._stood.pop()
            self.problem = "The gun points away from the screen. Shoot again."
            return
        # What a shot in a game would hit: the smoothed aim at the pull.
        miss = (np.array(aimed[-1].aim) - self.target) * self._screen
        raw = np.array([m.raw for m in aimed]) * self._screen
        spread = float(np.sqrt(raw.var(axis=0).sum()))
        self._misses.append((float(np.linalg.norm(miss)), spread))
        if len(self._misses) < len(CHECK_TARGETS):
            return
        misses, spreads = np.array(self._misses).T
        name = "from here" if self.phase is Phase.CHECK else "after a step aside"
        self.report.append(
            Accuracy(
                name, float(np.median(misses)), misses.max(), float(np.median(spreads))
            )
        )
        self._misses = []
        if self.phase is Phase.CHECK:
            self._from = np.mean(self._stood, axis=0)
            self.moved_mm = 0.0
            self.phase = Phase.ASIDE
        else:
            self.phase = Phase.FREE


def _mean(steady: list[_Moment]) -> Seen:
    """One picture's worth, less noisy."""
    there = np.array([m.seen.there for m in steady])
    enough = there.mean(axis=0) >= Session.LEAST
    # Only pictures with all of those, or a ball that comes and goes would
    # pull the others' average aside.
    whole = [m.seen for m, t in zip(steady, there, strict=True) if t[enough].all()]
    if not whole:
        enough = there[-1]
        whole = [steady[-1].seen]
    return Seen(
        np.mean([seen.uv for seen in whole], axis=0),
        np.mean([seen.r for seen in whole], axis=0),
        enough,
    )

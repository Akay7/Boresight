"""A simulated player: aims, sways, and is a little off."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from scene import SIZE, TV, Webcam, aimed

from boresight_balls.pose import Seen

HOME = np.array([100.0, 100.0, 1950.0])
ASIDE = np.array([350.0, 0.0, 300.0])  # from home to the second place


class Shooter:
    def __init__(
        self,
        layout,
        seed=0,
        *,
        sight=10.0,  # mm on the screen, each way
        focal=1.0,  # the real one, as a share of the usual
        looks=1.0,  # how big the balls look
        noise=0.15,  # px, one picture
        webcam=None,
    ):
        self.rng = np.random.default_rng(seed)
        self.layout = np.asarray(layout, float)
        webcam = webcam or Webcam()
        self.webcam = replace(webcam, focal=webcam.focal * focal)
        self.sight, self.looks, self.noise = sight, looks, noise

    def hold(self, target, place):
        """Where the balls are while aiming at a target from a place."""
        lean = [120 * (0.5 - target[0]), 80 * (target[1] - 0.5), 0]
        muzzle = place + self.rng.normal(0, 25, 3) + lean
        meant = np.asarray(target) + self.rng.normal(0, self.sight, 2) / TV
        return aimed(self.layout, meant, muzzle, roll=self.rng.normal(0, 4))

    def see(self, balls, pictures=1, names=None) -> Seen:
        """The balls as the finder reports them, averaged over some pictures."""
        centres, radii = self.webcam.sees(balls)
        n = len(balls)
        shake = self.rng.normal(0, self.noise, (n, 2)) / np.sqrt(pictures)
        size = 1 + self.rng.normal(0, 0.01, n) / np.sqrt(pictures)
        return Seen(centres + shake, radii * self.looks * size, np.ones(n, bool))


PICTURE = SIZE
SCREEN_MM = tuple(TV)

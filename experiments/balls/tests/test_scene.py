import numpy as np
import pytest
from scene import BALL_MM, THREE, Webcam, aimed, photograph


@pytest.mark.parametrize("lit", [True, False])
def test_the_drawn_balls_are_where_the_webcam_sees_them(lit):
    webcam = Webcam()
    balls = aimed(THREE, (0.3, 0.6), (100, 100, 1950), roll=5)
    centres, radii = webcam.sees(balls)
    dark = np.zeros((1080, 1920, 3))
    for centre, radius in zip(centres, radii, strict=True):
        picture = photograph(
            dark, [centre], [radius], [(200, 200, 200)], lit=lit, noise=0, jpeg=False
        )
        # The ball is brighter than the glow around a lit one, and an unlit
        # one has no glow.
        ys, xs = np.nonzero(picture.max(axis=2) > (100 if lit else 25))
        middle = np.array([xs.min() + xs.max(), ys.min() + ys.max()]) / 2
        assert middle == pytest.approx(centre, abs=0.6)
        assert np.ptp(xs) / 2 == pytest.approx(radius, abs=1.2)


def test_a_ball_straight_ahead_is_in_the_middle_with_the_right_size():
    webcam = Webcam(at=np.zeros(3), axes=np.eye(3))
    centres, radii = webcam.sees([[0, 0, 2000]])
    assert centres[0] == pytest.approx([959.5, 539.5])
    assert radii[0] == pytest.approx(webcam.focal * BALL_MM / 2 / 2000)

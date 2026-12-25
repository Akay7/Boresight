import numpy as np
import pytest
from boresight_hand.aim import CALIBRATION_TARGETS, CHECK_TARGETS
from scene import THREE, TV
from shooter import ASIDE, HOME, PICTURE, SCREEN_MM, Shooter
from test_calibration import measured

from boresight_balls.pose import Optics, Seen, solve
from boresight_balls.session import Phase, Session


class Game:
    """A simulated player in front of a session, at 30 pictures a second."""

    def __init__(self, check=True, sight=5.0, off=2.0, seed=0):
        self.gun = measured(THREE, off, seed)
        self.player = Shooter(THREE, seed, sight=sight)
        self.session = Session(self.gun, SCREEN_MM, PICTURE, check)
        self.usual = Optics.usual(self.gun, PICTURE)
        self.place = HOME
        self.t = 0.0

    def frame(self, balls, hidden=()):
        self.t += 1 / 30
        seen = self.player.see(balls)
        there = np.array([name not in hidden for name in self.gun.names])
        seen = Seen(seen.uv, seen.r, there)
        rig = self.session.rig
        shape, optics = (
            (rig.shape, rig.optics) if rig else (self.gun.shapes[0], self.usual)
        )
        self.session.update(self.t, seen, solve(shape, seen, optics))

    def hold(self, target, seconds=0.8, hidden=()):
        balls = self.player.hold(target, self.place)
        for _ in range(round(seconds * 30)):
            self.frame(balls + self.player.rng.normal(0, 0.3, 3), hidden)

    def shoot(self, **how):
        self.hold(self.session.target or (0.5, 0.5), **how)
        return self.session.pull(self.t)

    def round(self):
        phase, shots = self.session.phase, 0
        while self.session.phase is phase and shots < 20:
            assert self.shoot(), self.session.problem
            shots += 1
        return shots


def test_a_player_goes_through_all_of_it_and_gets_both_results():
    game = Game()
    session = game.session
    assert game.round() == len(CALIBRATION_TARGETS)
    assert session.phase is Phase.MOVE
    game.place = HOME + ASIDE
    assert game.round() == 1  # ready
    assert session.phase is Phase.SECOND
    assert session.aim is None
    assert game.round() == len(CALIBRATION_TARGETS)
    assert session.phase is Phase.CHECK, session.problem
    game.place = HOME
    assert game.round() == len(CHECK_TARGETS)
    assert session.phase is Phase.ASIDE
    game.place = HOME + [300, 0, 0]
    game.round()
    assert session.phase is Phase.CHECK_ASIDE
    assert game.round() == len(CHECK_TARGETS)

    assert session.phase is Phase.FREE and session.target is None
    here, aside = session.report
    assert (here.name, aside.name) == ("from here", "after a step aside")
    for part in session.report:
        assert 0 < part.typical < 20
        assert part.typical <= part.worst < 60
        assert 0 < part.jitter < 10

    game.hold((0.25, 0.7), 2)
    miss = np.linalg.norm((np.array(session.aim) - (0.25, 0.7)) * TV)
    assert miss < 40


def test_without_the_check_aiming_starts_after_the_calibration():
    game = Game(check=False)
    game.round()
    game.place = HOME + ASIDE
    game.round()
    game.round()
    assert game.session.phase is Phase.FREE
    assert game.session.report == []


@pytest.mark.parametrize(
    "how, why",
    [
        ({"hidden": ["blue"]}, "The blue ball was hidden"),
        ({"hidden": ["blue", "magenta"]}, "The blue and magenta balls were hidden"),
        ({"seconds": 0.1}, "too quick"),
        ({"seconds": 0}, "before the gun was seen"),
    ],
)
def test_a_shot_that_cannot_be_measured_does_not_count(how, why):
    game = Game()
    first = game.session.target
    assert not game.shoot(**how)
    assert why in game.session.problem
    assert game.session.target == first
    game.t += 1
    assert game.shoot()
    assert game.session.problem == ""
    assert game.session.target != first


def test_a_moving_gun_does_not_count():
    game = Game()
    for i in range(24):
        game.frame(game.player.hold((0.2 + i / 40, 0.5), HOME + [8 * i, 0, 0]))
    assert not game.session.pull(game.t)
    assert "was moving" in game.session.problem


def test_the_shot_is_measured_before_the_pull():
    """The hand jerks as the finger pulls, and a shout is heard late."""
    game = Game(check=False)
    game.hold((0.5, 0.5))
    began = game.t
    for i in range(10):
        game.frame(game.player.hold((0.5, 0.5), HOME + [0, 30 * i, 0]))
    assert game.session.pull(began)


def test_the_player_has_to_move_before_the_second_round():
    game = Game()
    game.round()
    assert not game.shoot()
    assert "further" in game.session.problem
    assert game.session.phase is Phase.MOVE
    assert game.session.moved_mm < 200


def test_walking_back_repeats_the_second_round_only():
    game = Game()
    game.round()
    game.place = HOME + ASIDE
    game.round()
    game.place = HOME
    for _ in CALIBRATION_TARGETS:
        assert game.shoot()
    assert game.session.phase is Phase.SECOND
    assert "too close" in game.session.problem
    assert game.session.target == CALIBRATION_TARGETS[0]
    game.place = HOME + ASIDE
    game.round()
    assert game.session.phase is Phase.CHECK


def test_shots_at_the_wrong_targets_start_it_again():
    game = Game()
    game.round()
    game.place = HOME + ASIDE
    game.round()
    rng = np.random.default_rng(0)
    for _ in CALIBRATION_TARGETS:
        game.hold(rng.uniform(0, 1, 2))
        game.session.pull(game.t)
    assert game.session.phase is Phase.FIRST
    assert "do not agree" in game.session.problem
    assert game.session.rig is None

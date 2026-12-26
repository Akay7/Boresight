from boresight_hand.shooter import Shooter


class Cursor:
    """Records what happened, in order."""

    def __init__(self):
        self.did = []

    def move_absolute(self, x, y):
        self.did.append((x, y))

    def press(self):
        self.did.append("press")

    def release(self):
        self.did.append("release")

    def idle(self):
        self.did.append("idle")


def test_the_cursor_follows_the_aim():
    cursor = Cursor()
    shooter = Shooter(cursor)
    shooter.aimed(0.0, (0.1, 0.2))
    shooter.aimed(0.03, (0.3, 0.4))
    assert cursor.did == [(0.1, 0.2), (0.3, 0.4)]


def test_a_shot_lands_where_the_aim_was_when_it_began():
    cursor = Cursor()
    shooter = Shooter(cursor)
    for i in range(11):
        shooter.aimed(i * 0.03, (i / 10, 0.5))
    cursor.did.clear()
    assert shooter.fire(began=0.061, now=0.3) == (0.2, 0.5)
    assert cursor.did == [(0.2, 0.5), "press"]


def test_the_click_holds_still_then_ends_and_the_aim_goes_on():
    cursor = Cursor()
    shooter = Shooter(cursor)
    shooter.aimed(0.0, (0.5, 0.5))
    shooter.fire(began=0.0, now=0.01)
    cursor.did.clear()
    shooter.aimed(0.04, (0.6, 0.5))
    assert cursor.did == []
    shooter.aimed(0.08, (0.7, 0.5))
    assert cursor.did == ["release", (0.7, 0.5)]


def test_the_click_ends_even_when_the_hand_is_lost():
    cursor = Cursor()
    shooter = Shooter(cursor)
    shooter.aimed(0.0, (0.5, 0.5))
    shooter.fire(began=0.0, now=0.01)
    shooter.aimed(0.1, None)
    assert "release" in cursor.did


def test_no_shot_without_an_aim_at_that_moment():
    cursor = Cursor()
    shooter = Shooter(cursor)
    assert shooter.fire(began=0.0, now=0.2) is None
    shooter.aimed(1.0, (0.5, 0.5))
    assert shooter.fire(began=0.5, now=1.0) is None
    assert "press" not in cursor.did


def test_two_quick_shots_are_two_clicks():
    cursor = Cursor()
    shooter = Shooter(cursor)
    for i in range(20):
        t = i * 0.03
        shooter.aimed(t, (0.5, 0.5))
        if i in (5, 12):
            assert shooter.fire(began=t, now=t)
    assert cursor.did.count("press") == cursor.did.count("release") == 2


def test_a_lost_hand_lets_the_cursor_go_and_closing_releases():
    cursor = Cursor()
    shooter = Shooter(cursor)
    shooter.aimed(0.0, (0.5, 0.5))
    shooter.aimed(0.1, None)
    assert cursor.did[-1] != "idle"  # a short dropout
    shooter.aimed(0.5, None)
    assert cursor.did[-1] == "idle"
    shooter.aimed(0.6, (0.5, 0.5))
    shooter.fire(began=0.6, now=0.6)
    shooter.close()
    assert "release" in cursor.did


def test_aiming_past_the_screen_stays_off_its_edge():
    cursor = Cursor()
    shooter = Shooter(cursor)
    shooter.aimed(0.0, (-0.4, 1.3))
    assert cursor.did == [(0.01, 0.99)]


def test_a_held_button_follows_the_aim_until_it_is_released():
    cursor = Cursor()
    shooter = Shooter(cursor)
    shooter.aimed(0.0, (0.5, 0.5))
    cursor.did.clear()
    assert shooter.press(0.01) == (0.5, 0.5)
    for i in range(1, 11):
        shooter.aimed(i * 0.03, (0.5, 0.5 + i / 100))
    shooter.release()
    assert cursor.did[:2] == [(0.5, 0.5), "press"]
    assert cursor.did[-2:] == [(0.5, 0.6), "release"]
    assert cursor.did.count("press") == cursor.did.count("release") == 1
    shooter.release()  # the key coming up twice is nothing new
    assert cursor.did.count("release") == 1


def test_a_held_button_goes_up_when_the_aim_is_lost_and_stays_up():
    cursor = Cursor()
    shooter = Shooter(cursor)
    shooter.aimed(0.0, (0.5, 0.5))
    shooter.press(0.0)
    shooter.aimed(0.1, None)
    assert "release" not in cursor.did  # a short dropout
    shooter.aimed(0.5, None)
    assert cursor.did[-2:] == ["release", "idle"]
    shooter.aimed(0.6, (0.5, 0.5))  # the key is still down
    assert cursor.did.count("press") == 1
    assert shooter.press(0.6)


def test_a_shout_during_a_hold_changes_nothing():
    cursor = Cursor()
    shooter = Shooter(cursor)
    shooter.aimed(0.0, (0.5, 0.5))
    shooter.press(0.0)
    cursor.did.clear()
    assert shooter.fire(began=0.0, now=0.01) is None
    assert cursor.did == []


def test_pressing_during_a_click_ends_the_click_first():
    cursor = Cursor()
    shooter = Shooter(cursor)
    shooter.aimed(0.0, (0.5, 0.5))
    shooter.fire(began=0.0, now=0.0)
    cursor.did.clear()
    shooter.press(0.02)
    assert cursor.did == ["release", (0.5, 0.5), "press"]
    shooter.aimed(0.1, (0.6, 0.5))  # the old click's end does not end the hold
    assert cursor.did[-1] == (0.6, 0.5)


def test_no_press_without_an_aim_and_closing_ends_a_hold():
    cursor = Cursor()
    shooter = Shooter(cursor)
    assert shooter.press(0.0) is None
    shooter.aimed(1.0, (0.5, 0.5))
    assert shooter.press(1.5) is None
    assert "press" not in cursor.did
    shooter.press(1.0)
    shooter.close()
    assert "release" in cursor.did

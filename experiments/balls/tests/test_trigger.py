import errno
from types import SimpleNamespace

import pytest

from boresight_balls.trigger import (
    MILK,
    Keys,
    Node,
    TriggerError,
    check,
    list_nodes,
    rule,
)

TOP, BOTTOM = 44, 45  # Z and X
NODES = [
    Node("/dev/input/event3", "046d:c31c", "Desk keyboard"),
    Node("/dev/input/event7", MILK, "2% Milk"),
    Node("/dev/input/event8", MILK, "2% Milk Consumer Control"),
]


class Device:
    def __init__(self, path):
        self.path = path
        self.events = []
        self.taken = self.closed = self.gone = False

    def grab(self):
        self.taken = True

    def read(self):
        if self.gone:
            raise OSError(errno.ENODEV, "no such device")
        events, self.events = self.events, []
        return events

    def close(self):
        self.closed = True


class Desk:
    """A keyboard, a clock, and what came out."""

    def __init__(self):
        self.now = 0.0
        self.said = []
        self.nodes = list(NODES)
        self.devices = {}
        self.keys = Keys(
            MILK,
            chosen=lambda: self.said.append("chosen"),
            pressed=lambda t: self.said.append(("down", t)),
            released=lambda t: self.said.append(("up", t)),
            again=lambda: self.said.append("again"),
            connected=lambda there: self.said.append(("there", there)),
            nodes=lambda: self.nodes,
            open_node=self.open,
            wait=lambda devices, *_: ([d for d in devices if d.events or d.gone],),
            clock=lambda: self.now,
        )

    def open(self, path):
        self.devices[path] = Device(path)
        return self.devices[path]

    def key(self, code, value, at):
        self.now = at
        event = SimpleNamespace(type=1, code=code, value=value)
        self.devices["/dev/input/event7"].events.append(event)
        self.keys.step()


@pytest.fixture
def desk():
    desk = Desk()
    assert desk.keys._open()
    return desk


def test_only_the_chosen_keyboard_is_opened_and_it_is_taken(desk):
    assert set(desk.devices) == {"/dev/input/event7", "/dev/input/event8"}
    assert all(device.taken for device in desk.devices.values())
    desk.keys.stop()
    assert all(device.closed for device in desk.devices.values())


def test_the_first_key_becomes_the_trigger_and_can_be_held(desk):
    desk.key(BOTTOM, 1, 1.0)
    desk.key(BOTTOM, 0, 1.1)
    assert desk.said == ["chosen"]  # that press is not a shot
    desk.key(BOTTOM, 1, 2.0)
    for i in range(5):
        desk.key(BOTTOM, 2, 2.5 + i / 30)  # the kernel's repeats
    desk.key(BOTTOM, 0, 4.0)
    assert desk.said[1:] == [("down", 2.0), ("up", 4.0)]


def test_the_other_key_held_for_two_seconds_starts_again(desk):
    desk.key(TOP, 1, 0.0)
    desk.key(TOP, 0, 0.1)
    desk.key(BOTTOM, 1, 1.0)
    desk.key(BOTTOM, 0, 2.5)  # too short
    assert desk.said == ["chosen"]
    desk.key(BOTTOM, 1, 3.0)
    desk.now = 5.0
    desk.keys.step()
    assert desk.said == ["chosen", "again"]
    desk.key(BOTTOM, 0, 5.5)
    desk.key(BOTTOM, 1, 6.0)  # may become the trigger now
    assert desk.keys.trigger == BOTTOM


def test_unplugging_with_the_key_down_lets_go():
    desk = Desk()
    keys = desk.keys
    keys._open()
    desk.key(TOP, 1, 0.0)
    desk.key(TOP, 0, 0.1)
    desk.key(TOP, 1, 1.0)
    desk.devices["/dev/input/event7"].gone = True
    desk.now = 1.5
    keys.step()
    assert desk.said[-1] == ("up", 1.5)
    assert not keys._devices

    # The thread says so once, and picks the keyboard up when it returns.
    desk.said.clear()
    desk.nodes, back = NODES[:1], desk.nodes
    looks = []

    def look(seconds):
        looks.append(seconds)
        if len(looks) == 3:
            desk.nodes = back

    keys._stop.wait = look
    step = keys.step

    def once():
        step()
        keys._stop.set()

    keys.step = once
    keys._run()
    assert desk.said == [("there", False), ("there", True)]
    assert keys.trigger == TOP  # still knows its trigger


def test_a_keyboard_that_may_not_be_read_gets_its_rule():
    check(MILK, NODES, may_read=lambda path: True)
    with pytest.raises(TriggerError) as error:
        check(MILK, NODES, may_read=lambda path: False)
    assert rule(MILK) in str(error.value)
    assert 'idVendor}=="5342"' in rule(MILK) and 'idProduct}=="3225"' in rule(MILK)


def test_a_keyboard_that_is_not_there_lists_the_others():
    with pytest.raises(TriggerError, match="046d:c31c Desk keyboard"):
        check(MILK, NODES[:1])


def test_devices_are_listed_without_permission_to_read_them(tmp_path):
    def device(number, bus, keys):
        of = tmp_path / f"event{number}" / "device"
        (of / "id").mkdir(parents=True)
        (of / "capabilities").mkdir()
        for name, text in {
            "id/bustype": bus,
            "id/vendor": "5342",
            "id/product": "3225",
            "capabilities/key": keys,
            "name": "2% Milk",
        }.items():
            (of / name).write_text(text + "\n")

    device(10, "0003", "1000000000007 ff9f207ac14057ff")
    device(2, "0003", "0")  # no keys
    device(3, "0011", "1")  # not USB
    assert list_nodes(tmp_path) == [Node("/dev/input/event10", MILK, "2% Milk")]

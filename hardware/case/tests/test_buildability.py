"""The buildability checks: each must catch the faults planted for it, and
the guns must have no fault that is not on the list."""

from __future__ import annotations

import manifold3d as m3
import pytest

from boresight_case.buildability import known, reach, registry, report, use
from boresight_case.buildability.faults import BASES
from boresight_case.buildability.plan import (
    GUN,
    Finding,
    Join,
    Lead,
    Place,
    Plan,
    State,
    Step,
    Subject,
    Use,
)
from boresight_case.buildability.registry import Case

registry.load()
FAULTS = [(c, f) for c in registry.CHECKS.values() for f in c.faults]


@pytest.mark.parametrize("name", BASES)
def test_the_guns_faults_are_planted_in_are_sound(name):
    assert [f.text() for f in registry.run_all(BASES[name]())] == []


@pytest.mark.parametrize("check", registry.CHECKS)
def test_every_check_has_a_fault_to_catch(check):
    assert registry.CHECKS[check].faults, f"{check} has no planted fault"


@pytest.mark.parametrize(
    ("check", "fault"), FAULTS, ids=[f"{c.name}: {f.name}" for c, f in FAULTS]
)
def test_a_planted_fault_is_caught(check, fault):
    found = check.run(fault.plant(BASES[fault.base]()))
    assert any(
        all(any(n in t for t in (*f.parts, f.detail)) for n in fault.names)
        for f in found
    ), [f.text() for f in found]


def test_a_check_that_goes_quiet_fails_the_suite():
    """The harness itself: a check that reports nothing misses its fault."""
    check, fault = FAULTS[0]
    quiet = registry.Check(check.name, lambda case: [], [fault])
    with pytest.raises(AssertionError):
        test_a_planted_fault_is_caught(quiet, fault)


# -- the list of known faults ----------------------------------------------------------

LISTED = known.Known(
    "hub", "The hub does not go in.", "motion", ("hub *",), ("modular*",)
)


def test_a_listed_fault_is_known_and_any_other_is_new():
    hub = Finding("motion", ("hub switch", "receiver"), "hits it")
    other = Finding("motion", ("barrel", "receiver"), "hits it")
    old, new = known.sort("modular x", [hub, other], [LISTED])
    assert [(k.id, f) for k, f in old] == [("hub", hub)] and new == [other]


def test_a_listed_fault_is_known_only_for_its_guns_and_its_check():
    hub = Finding("motion", ("hub switch", "receiver"), "hits it")
    assert known.sort("small", [hub], [LISTED])[1] == [hub]
    reach = Finding("reach", ("hub switch", "receiver"), "no way in")
    assert known.sort("modular x", [reach], [LISTED])[1] == [reach]


def test_every_entry_of_the_list_says_what_is_wrong():
    for k in known.known():
        assert k.what.endswith(".") and k.guns and k.parts, k.id


# -- what must pass, beside what must not ----------------------------------------------


@pytest.mark.parametrize("tool", reach.TOOLS)
def test_each_tool_reaches_in_the_open_and_not_past_a_lid(tool):
    """And from the side it is brought from, whichever that is."""
    lid = m3.Manifold.cube([60, 60, 2], True)
    for way, turn in (((0, 0, 1), (0, 0, 0)), ((0, -1, 0), (90, 0, 0))):
        parts = {"lid": lid.translate([0, 0, 12]).rotate(turn)}
        state = State(group={"lid": GUN})
        toy = Subject("toy", parts, {})
        found = reach.blocked(toy, state, GUN, tool, (0, 0, 0), (way,), ())
        assert found and list(found) == ["lid"], (tool, way)
        other = tuple(-w for w in way)
        assert not reach.blocked(toy, state, GUN, tool, (0, 0, 0), (way, other), ())


def _gap(size: float) -> Case:
    """Two walls `size` apart, with a trigger's face against one."""
    walls = m3.Manifold.cube([10, 80, 60], True)
    parts = {
        "back": walls.translate([-5, 0, 0]),
        "front": walls.translate([5 + size, 0, 0]),
    }
    finger = Use("a finger", use.across((0, 0, 0), 0.0), 17.0, 30.0, "mm")
    return Case(Subject("toy", parts, {}, uses=(finger,)), Plan("toy", ()))


@pytest.mark.parametrize("size", (8.0, 14.9, 17.5, 25.0))
def test_the_room_for_a_finger_is_measured(size):
    ((_, room, stopped),) = use.measured(_gap(size))
    assert room == pytest.approx(size, abs=0.4) and stopped == ("front",)
    assert bool(use.use(_gap(size))) == (size < 17.0)


def test_room_past_the_most_worth_measuring_is_not_a_problem():
    ((u, room, stopped),) = use.measured(_gap(60.0))
    assert (room, stopped) == (u.most, ()) and use.use(_gap(60.0)) == []


def test_a_report_says_how_much_room_there_is():
    text = report._report(BASES["small"]()).text()
    assert "Room in the finished gun:" in text
    for name in ("camera's view", "finger on the trigger", "USB cable"):
        assert name in text


def test_every_tool_says_where_its_size_comes_from():
    for name, tool in reach.TOOLS.items():
        assert tool.source.startswith(("guess:", "datasheet:")), name


def _bridge(span: float) -> Case:
    legs = m3.Manifold.cube([span + 10, 5, 10])
    part = legs - m3.Manifold.cube([span, 7, 6]).translate([5, -1, -1])
    return Case(Subject("toy", {}, {}, printed={"piece": part}), Plan("toy", ()))


def test_a_nine_mm_bridge_prints():
    check = registry.CHECKS["printing"]
    assert check.run(_bridge(9.0)) == []
    assert check.run(_bridge(11.0))


@pytest.mark.parametrize(
    ("end", "caught"), (((1.6, 1.6, 6.0), False), ((20.0, 20.0, 6.0), True))
)
def test_a_wired_part_goes_through_a_hole_if_its_free_end_does(end, caught):
    wall = m3.Manifold.cube([40, 40, 2], True) - m3.Manifold.cube([10, 10, 4], True)
    parts = {"wall": wall, "switch": m3.Manifold.cube([9, 9, 6], True)}
    lead = Lead(("switch", "board"), ((0, 0, -3), (0, 0, -30)), 60, plug=(end, end))
    steps = (
        Step("", (Place(("wall",)), Place(("switch",), into="bench"))),
        Step("", (Join("lead", 0, "iron"), Place(("@bench",), ((0, 0, 40),)))),
    )
    case = Case(Subject("toy", parts, {"lead": lead}), Plan("toy", steps))
    found = registry.CHECKS["openings"].run(case)
    assert bool(found) == caught, [f.text() for f in found]

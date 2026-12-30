"""Faults planted in sound guns, one or more for every check. Each must be
reported by its check, naming what is wrong."""

from __future__ import annotations

from dataclasses import replace
from functools import cache

import manifold3d as m3

# The checks register themselves when they are imported.
import boresight_case.buildability.leads
import boresight_case.buildability.motion
import boresight_case.buildability.order
import boresight_case.buildability.printing
import boresight_case.buildability.reach
import boresight_case.buildability.use  # noqa: F401
from boresight_case.buildability import netlist as N
from boresight_case.buildability.plan import (
    GUN,
    Apply,
    Drive,
    Fill,
    Held,
    Join,
    Lay,
    Lead,
    Offer,
    Pad,
    Passage,
    Place,
    Plan,
    Step,
    Subject,
    Touch,
)
from boresight_case.buildability.registry import Case, fault

UP = (0.0, 0.0, 1.0)


def _box(x0, x1, y0, y1, z0, z1) -> m3.Manifold:
    return m3.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


# -- the sound guns faults are planted in ----------------------------------------------


@cache
def small() -> Case:
    from boresight_case.buildability.plans.small import case

    return case()


@cache
def toy() -> Case:
    """An open tray with a block in it, a plate with a hole over nothing, a
    screw, a lead from the block to a lug, and a port in the tray's side."""
    tray = _box(0, 40, 0, 40, 0, 20) - _box(3, 37, 3, 37, 3, 21)
    tray = tray - _box(15, 28, -1, 4, 5, 12)  # the port's opening
    parts = {
        "tray": tray,
        "block": _box(5, 15, 5, 15, 3.1, 10),
        "lug": _box(20, 25, 22, 27, 3.1, 10),
        "screw": _box(20, 23, 8, 11, 3.1, 12),
        "nut": _box(19, 24, 7, 12, 3.1, 4.5),
    }
    lead = Lead(
        ("block", "lug"),
        ((10, 10, 10), (22.5, 24.5, 10)),
        40.0,
        stow=(5, 35, 16, 24, 4, 19),
    )
    out = ((0.0, 0.0, 40.0),)
    plan = Plan(
        "toy",
        (
            Step("Put the parts in.", (Place(("tray",)), Place(("block", "lug"), out))),
            Step("Drive the screw.", (Drive("screw", ("nut",), "hex key 2.5", UP),)),
            Step(
                "Wire it.",
                (
                    Lay(("lead",)),
                    Join("lead", 0, "iron", (UP,)),
                    Join("lead", 1, "fingers", (UP,)),
                ),
            ),
            Step(
                "Test it.",
                (
                    Touch("the lug", (22.5, 24.5, 10), "probe", (UP,), ("lug",)),
                    Touch(
                        "the port", (21.5, 0, 8.5), "usb-c plug", ((0.0, -1.0, 0.0),)
                    ),
                    Apply("DRIVE", "OUT", ("board lead",)),
                ),
            ),
        ),
    )
    ways = (Passage("across", ((5, 20, 12), (35, 20, 12)), 3, 1.4, ("tray", "block")),)
    subject = Subject(
        "toy",
        parts,
        {"lead": replace(lead, ways=("signal",))},
        passages=ways,
        rooms={"above the lug": _box(20, 25, 22, 27, 10.1, 12)},
        printed={"block": parts["block"]},
    )
    return Case(subject, plan, netlist=circuit())


def circuit() -> N.Netlist:
    """Fused cells, a switch, a regulator, a diode, a load, a 3.3 V input,
    and a host that joins after the diode when the cells are off."""
    est = "estimate: a toy"
    return N.Netlist(
        "toy",
        (
            N.Supply("cells", "CELL", (4.0, 6.0), est, cells=True),
            N.Supply("host", "OUT", (4.75, 5.25), est),
        ),
        (
            N.Link("cell fuse", "CELL", "CONTACT", "fuse", 3.0, est),
            N.Link("switch", "CONTACT", "IN", "switch", 2.0, est),
            N.Link("diode", "REG", "OUT", "diode", 1.5, est),
            N.Link("board lead: IO1", "DRIVE", "BOARD IO1"),
        ),
        (N.Regulator("regulator", "IN", "REG", (3.0, 12.0), 5.0, 1.5, est),),
        (N.Load("board", "OUT", 1.0, (4.75, 5.5), est),),
        (N.Pin("board IO1", "BOARD IO1", 3.6, est),),
        (N.Pole("contact +", "CONTACT", said="a mark on the drawer"),),
        (
            N.Use("on cells", frozenset({"cells"}), frozenset({"switch"})),
            N.Use("on a host", frozenset({"host"})),
        ),
        bare=("CONTACT",),
        leads={"lead": ("signal",)},
    )


BASES = {"small": small, "toy": toy}


def _add(case: Case, part: str, more: m3.Manifold) -> Case:
    s = case.subject
    return case.broken(subject=s.with_part(part, s.parts[part] + more))


def _net(case: Case, **fields) -> Case:
    return case.broken(netlist=case.netlist.changed(**fields))


def _swap(items, name: str, **fields):
    """The items with the one called `name` changed."""
    assert any(i.name == name for i in items), name
    return tuple(replace(i, **fields) if i.name == name else i for i in items)


def _steps(case: Case, *steps: Step) -> Case:
    return case.broken(build=Plan(case.build.name, steps))


def _without(case: Case, *gone) -> Case:
    """The steps without some of their actions."""
    kept = (
        Step(s.text, tuple(a for a in s.actions if a not in gone))
        for s in case.build.steps
    )
    return _steps(case, *kept)


def _lead(case: Case, name: str, **fields) -> Case:
    s = case.subject
    leads = {**s.leads, name: replace(s.leads[name], **fields)}
    return case.broken(subject=replace(s, leads=leads))


def _find(case: Case, kind: type, **fields):
    """The one action of a kind with these fields."""
    (found,) = (
        a
        for _, a in case.build.actions()
        if isinstance(a, kind) and all(getattr(a, k) == v for k, v in fields.items())
    )
    return found


# -- complete --------------------------------------------------------------------------


@fault("complete", "a part no step places", "small", "lens cap")
def _forgotten(case):
    parts = {**case.subject.parts, "lens cap": _box(0, 1, 0, 1, 0, 1)}
    return case.broken(subject=replace(case.subject, parts=parts))


@fault("complete", "a part two steps place", "toy", "block", "2 times")
def _twice(case):
    again = Step("Put the block in.", (Place(("block",), ((0.0, 0.0, 40.0),)),))
    return _steps(case, *case.build.steps, again)


@fault("complete", "an end no step joins", "small", "GND 3, at button B")
def _unjoined(case):
    steps = [
        Step(
            s.text,
            tuple(
                a
                for a in s.actions
                if not (isinstance(a, Join) and a.lead == "GND 3" and a.end == 0)
            ),
        )
        for s in case.build.steps
    ]
    return _steps(case, *steps)


# -- motion, clips, openings, room -----------------------------------------------------


@fault("complete", "a board left on the bench", "small", "ESP32-CAM", "never leaves")
def _left_on_the_bench(case):
    return _without(case, _find(case, Place, what=("@board",)))


@fault("complete", "a group nobody made", "small", "@boards")
def _misnamed(case):
    steps = [
        Step(
            s.text,
            tuple(
                replace(a, what=("@boards",))
                if isinstance(a, Place) and a.what == ("@board",)
                else a
                for a in s.actions
            ),
        )
        for s in case.build.steps
    ]
    return _steps(case, *steps)


# -- order -----------------------------------------------------------------------------


def _moved(case: Case, action, to: int) -> Case:
    """An action done first in step `to` instead of where it is."""
    steps = list(_without(case, action).build.steps)
    steps[to - 1] = Step(steps[to - 1].text, (action, *steps[to - 1].actions))
    return _steps(case, *steps)


@fault("order", "the seam glued too early", "small", "the seam", "small-right")
def _glued_early(case):
    return _moved(case, _find(case, Fill, what="the seam"), 5)


@fault("order", "the seam glued before the dry test", "small", "the seam", "undone")
def _glued_before_the_test(case):
    seam = _find(case, Fill, what="the seam")
    again = Touch("a last look", (0.0, 0.0, 200.0), "probe", (UP,))
    return _steps(case, *_without(case, seam).build.steps, Step("", (seam, again)))


@fault("order", "a glue left out", "small", "the glue wells", "never")
def _unglued(case):
    return _without(case, _find(case, Fill, what="the glue wells"))


@fault("order", "a test left out", "small", "the IO14 pin", "never")
def _untested(case):
    return _without(case, _find(case, Touch, what="the IO14 pin"))


@fault(
    "order", "a test before the joints it tests", "small", "the IO15 pin", "button B"
)
def _tested_early(case):
    return _moved(case, _find(case, Touch, what="the IO15 pin"), 6)


@fault("order", "a wire soldered before it is laid in", "small", "GND 2")
def _soldered_early(case):
    steps = list(case.build.steps)
    steps[4], steps[5] = steps[5], steps[4]
    return _steps(case, *steps)


# -- joints ----------------------------------------------------------------------------


def _pin(case: Case, part: str, name: str):
    (at,) = (
        t.at
        for t in case.subject.terminals
        if t.part == part and t.name.startswith(name)
    )
    return at


@fault("joints", "a wire on the pin next to its own", "small", "button B", "IO13")
def _next_pin(case):
    ends = case.subject.leads["button B"].ends
    return _lead(case, "button B", ends=(ends[0], _pin(case, "ESP32-CAM", "IO13")))


@fault("joints", "a ground wire on a switch's signal pin", "small", "button A", "IO14")
def _grounded(case):
    ends = case.subject.leads["GND 2"].ends
    return _lead(case, "GND 2", ends=(_pin(case, "button A", "signal"), ends[1]))


@fault("joints", "a wire that ends in the air", "small", "GND 1", "nearest pin")
def _in_the_air(case):
    (x, y, z), end = case.subject.leads["GND 1"].ends
    return _lead(case, "GND 1", ends=((x, y - 4.0, z), end))


@fault("joints", "a side switch turned round", "small", "button A", "turned")
def _turned(case):
    from boresight_case.small import layout as L

    x, z = L.BUTTONS["A"]
    s = case.subject
    turned = s.parts["button A"].translate([-x, 0, -z]).rotate([0, 90, 0])
    return case.broken(subject=s.with_part("button A", turned.translate([x, 0, z])))


@fault("motion", "a cut-out smaller than its switch", "small", "button A", "small-left")
def _tight_cut_out(case):
    from boresight_case.small import layout as L

    x, z = L.BUTTONS["A"]
    y = L.SIDE_PLATE_Y
    return _add(case, "small-left", _box(x + 6.5, x + 7.5, y - 1.5, y, z - 8, z + 8))


@fault("motion", "a way in that is blocked", "toy", "block", "tray")
def _lid(case):
    return _add(case, "tray", _box(3, 20, 3, 20, 15, 17))


@fault("motion", "a contact past its limit", "small", "cable", "small-left")
def _hard_press(case):
    contacts = tuple(
        replace(c, limit=5.0) if c.a == "cable" else c for c in case.subject.contacts
    )
    return case.broken(subject=replace(case.subject, contacts=contacts))


@fault("motion", "a wire the halves close on", "small", "small-right", "trigger")
def _shut_on_a_wire(case):
    s = case.subject
    out = s.lead_meshes["trigger"].translate([0, -2.5, 0])
    meshes = {**s.lead_meshes, "trigger": out}
    return case.broken(subject=replace(s, lead_meshes=meshes))


@fault("clips", "clips with nothing to catch on", "small", "button A")
def _no_clips(case):
    s = case.subject
    return case.broken(subject=s.with_part("button A", s.bare["button A"]))


@fault(
    "openings",
    "a switch wired before it goes in",
    "small",
    "button A",
    "small-left",
    "ESP32-CAM",
)
def _wired_first(case):
    """The small gun's order as it was first written."""
    steps = list(case.build.steps)
    fit, solder = steps[2], steps[5]
    first = Place(("small-left",))
    steps[2] = Step(fit.text, (first, *(replace(a, ways=()) for a in solder.actions)))
    steps[5] = Step(solder.text, fit.actions[1:])
    return _steps(case, *steps)


@fault("held", "a part that slides out", "toy", "the block")
def _slides(case):
    loose = Held("the block", "block", ((0.0, 0.0, 2.0),))
    return case.broken(subject=replace(case.subject, held=(loose,)))


@fault("pads", "a socket beside its board", "toy", "lug", "block")
def _off_board(case):
    pad = Pad("lug", (22.0, 10.0, 8.0), "block")
    return case.broken(subject=replace(case.subject, pads=(pad,)))


@fault("motion", "a board flat on the plastic", "small", "ESP32-CAM", "small-left")
def _no_joints(case: Case) -> Case:
    """There was once 0.2 mm in front of the header's first five pins."""
    from boresight_case.small import layout as L
    from boresight_case.vendor import ESP32_PCB

    x, z = L.BOARD_BACK_X + ESP32_PCB, L.BOARD_TOP_Z
    whole = case.subject.parts["small-left"] + _box(x + 0.3, x + 2, 8, 13, z - 15, z)
    return case.broken(subject=case.subject.with_part("small-left", whole))


@fault("room", "a bay too shallow for plugs", "small", "a plug on IO13, row +1")
def _shallow(case: Case) -> Case:
    """The bay was once 14 mm deep: enough for solder, not for a plug."""
    from boresight_case.small import layout as L

    x, z = L.PLUG_BAY_X, L.PLUG_BAY_Z0
    whole = case.subject.parts["small-right"] + _box(x, -14, -13, -9, z, -13)
    return case.broken(subject=case.subject.with_part("small-right", whole))


@fault("room", "no room for solder", "small", "solder on button A", "small-right")
def _no_solder_room(case):
    from boresight_case.small import layout as L

    x, z = L.BUTTONS["A"]
    y = L.SIDE_PINS_Y
    return _add(case, "small-right", _box(x - 8, x + 8, y - 2, y - 0.8, z - 8, z + 8))


# -- reach -----------------------------------------------------------------------------


@fault("reach", "a joint an iron cannot reach", "small", "button A")
def _behind_a_wall(case):
    """The side switches soldered after the right half is on."""
    steps = list(case.build.steps)
    steps[5], steps[7] = steps[7], steps[5]
    return _steps(case, *steps)


@fault("reach", "a screw under a shelf", "toy", "screw")
def _shelf(case):
    return _add(case, "lug", _box(18, 26, 6, 26, 15, 17))


@fault("reach", "a nut no tool can hold", "toy", "nut")
def _loose_nut(case):
    steps = list(case.build.steps)
    drive = steps[1].actions[0]
    held = replace(drive, nut_tool="wrench 5.5", nut_way=(0.0, 0.0, -1.0))
    steps[1] = Step(steps[1].text, (held,))
    return _steps(case, *steps)


@fault("reach", "a plug between two walls", "toy", "lead", "lug")
def _boxed_in(case):
    return _add(case, "tray", _box(26, 29, 17, 33, 3, 25) + _box(16, 19, 17, 33, 3, 25))


@fault("reach", "a pin a probe cannot touch", "toy", "the lug")
def _covered(case):
    return _add(case, "tray", _box(19, 26, 21, 28, 14, 15))


@fault("reach", "a port too deep for a plug", "toy", "the port")
def _deep_port(case):
    # The opening stays the size of the plug's shell; its body does not fit.
    return _add(
        case, "tray", _box(15, 28, -7, 3, 5, 12) - _box(16.7, 26.3, -8, 4, 6.8, 10.2)
    )


# -- leads -----------------------------------------------------------------------------


@fault("lead length", "a lead cut for the finished gun only", "toy", "lead")
def _taut(case):
    """Long enough at home; its lug is held 20 mm off while it is joined."""
    steps = list(case.build.steps)
    lay, one, two = steps[2].actions
    steps[0] = Step(steps[0].text, (Place(("tray",)), Place(("block",), ((0, 0, 40),))))
    steps[2] = Step(
        steps[2].text,
        (Place(("lug",), into="held"), Offer("held", (0, 0, 40)), lay, one, two),
    )
    steps[3] = Step(
        steps[3].text, (Place(("@held",), ((0, 0, 40),)), *steps[3].actions)
    )
    return _steps(case, *steps)


@fault("lead length", "a lead that is too short", "small", "trigger")
def _short(case):
    s = case.subject
    leads = {**s.leads, "trigger": replace(s.leads["trigger"], length=30.0)}
    return case.broken(subject=replace(s, leads=leads))


@fault("lead length", "a wire shorter than its groove", "small", "GND 2", "way through")
def _straight(case):
    """Long enough from pin to pin, but not round the way it is laid."""
    return _lead(case, "GND 2", length=45.0)


@fault("lead length", "a ribbon too short for its folds", "toy", "lead")
def _ribbon(case):
    """As long as the straight line, but its ends are round two corners."""
    s = case.subject
    lead = replace(s.leads["lead"], flat=True, length=24.0)
    return case.broken(subject=replace(s, leads={"lead": lead}))


@fault("stow", "a lead with nowhere to go", "toy", "lead")
def _bulky(case):
    s = case.subject
    lead = replace(s.leads["lead"], length=900.0, wires=3)
    return case.broken(subject=replace(s, leads={"lead": lead}))


@fault("laying", "a groove with a lid", "small", "trigger", "small-left")
def _lidded(case):
    return _add(case, "small-left", _box(-30, -20, -1, 0.5, -26, -21))


@fault("wires", "a mouth that pinches its wires", "small", "mouth upper")
def _pinched(case):
    from boresight_case.interfaces import Fit
    from boresight_case.mesh import to_manifold
    from boresight_case.small import body

    return _add(case, "small-right", to_manifold(body._mouths(Fit())))


@fault("wires", "a groove cut for one of its three wires", "small", "groove upper")
def _narrow(case):
    from boresight_case.interfaces import Fit
    from boresight_case.mesh import to_manifold
    from boresight_case.small import body, paths
    from boresight_case.small import layout as L

    def groove(wires):
        r = body.wire_radius(wires) + Fit().clearance
        return to_manifold(paths.groove(L.ROUTES["upper"]["path"], r, L.MIN_BEND))

    return _add(case, "small-left", groove(3) - groove(1))


@fault("wires", "a wall across a way", "toy", "across", "tray")
def _walled(case):
    return _add(case, "tray", _box(20, 22, 3, 37, 3, 19))


@fault("wires", "a groove made for thinner wire", "small", "groove upper")
def _thick(case):
    s = case.subject
    ways = tuple(
        replace(p, diameter=1.9) if p.name == "groove upper" else p for p in s.passages
    )
    return case.broken(subject=replace(s, passages=ways))


# -- printing --------------------------------------------------------------------------


def _printed(case: Case, part: m3.Manifold) -> Case:
    return case.broken(subject=replace(case.subject, printed={"piece": part}))


@fault("printing", "a floor one layer thick", "toy", "piece", "skin")
def _skin(case):
    part = _box(0, 20, 0, 20, 0, 6) - _box(3, 17, 3, 17, 0.25, 7)
    return _printed(case, part)


@fault("printing", "a shelf held at one end", "toy", "piece", "overhang")
def _one_end(case):
    return _printed(case, _box(0, 5, 0, 5, 0, 10) + _box(0, 13, 0, 5, 7, 10))


@fault("printing", "a bridge that is too long", "toy", "piece", "overhang")
def _long_bridge(case):
    return _printed(case, _box(0, 24, 0, 5, 0, 10) - _box(5, 19, -1, 6, -1, 5))


@fault("printing", "a start in mid-air", "toy", "piece", "overhang")
def _mid_air(case):
    return _printed(
        case,
        _box(0, 5, 0, 5, 0, 10) + _box(0, 15, 0, 5, 9, 10) + _box(10, 15, 0, 5, 4, 10),
    )


@fault("printing", "a wall too thin to print", "toy", "piece", "thin")
def _thin_wall(case):
    return _printed(
        case,
        _box(0, 5, 0, 5, 0, 10)
        + _box(10, 15, 0, 5, 0, 10)
        + _box(4.9, 10.1, 2, 2.25, 0, 10),
    )


# -- electronics -----------------------------------------------------------------------


@fault("over-voltage", "a bench test that puts 5 V on a 3.3 V pin", "toy", "board IO1")
def _bench_test(case):
    steps = list(case.build.steps)
    last = steps[-1]
    steps[-1] = Step(last.text, (*last.actions[:-1], Apply("DRIVE", "OUT")))
    return _steps(case, *steps)


@fault("over-voltage", "cells past a regulator's limit", "toy", "regulator")
def _fresh_cells(case):
    return _net(case, supplies=_swap(case.netlist.supplies, "cells", volts=(9.0, 14.0)))


@fault("back-feed", "cells on while a host is plugged in", "toy", "host")
def _both(case):
    both = N.Use("both", frozenset({"cells", "host"}), frozenset({"switch"}))
    return _net(case, uses=(*case.netlist.uses, both))


@fault("short", "a contact joined to ground", "toy", "cells")
def _shorted(case):
    return _net(case, links=(*case.netlist.links, N.Link("whisker", "IN", N.GND)))


@fault("overload", "a charger too weak for the board", "small", "the USB charger")
def _weak_charger(case):
    return _net(
        case, supplies=_swap(case.netlist.supplies, "the USB charger", amps=0.3)
    )


@fault("unsupplied", "a cable too long and thin", "small", "ESP32-CAM")
def _thin_cable(case):
    """5 m of 28 AWG."""
    return _net(case, links=_swap(case.netlist.links, "cable 5V: 5V", ohms=2.1))


@fault("back-feed", "an adapter and the cable at once", "small", "the serial adapter")
def _both_supplies(case):
    both = N.Use("both", frozenset(s.name for s in case.netlist.supplies))
    return _net(case, uses=(*case.netlist.uses, both))


@fault("returns", "a ground wire left out", "small", "IO13")
def _no_ground(case):
    links = tuple(k for k in case.netlist.links if not k.name.startswith("GND 2"))
    return _net(case, links=links)


@fault("ways", "a wire the gun does not have", "small", "cable GND")
def _no_wire(case):
    s = case.subject
    leads = {n: k for n, k in s.leads.items() if n != "cable GND"}
    return case.broken(subject=replace(s, leads=leads))


@fault("overload", "a switch too small for what it feeds", "toy", "switch")
def _small_switch(case):
    return _net(case, links=_swap(case.netlist.links, "switch", amps=0.5))


@fault("unsupplied", "a part whose supply no wire brings", "toy", "sensor")
def _no_supply(case):
    sensor = N.Load("sensor", "3V3", 0.01, (3.0, 3.6), "estimate: a toy")
    return _net(case, loads=(*case.netlist.loads, sensor))


@fault("fuse", "bare contacts with no fuse", "toy", "cells")
def _unfused(case):
    return _net(case, links=_swap(case.netlist.links, "cell fuse", kind="wire"))


@fault("polarity", "a contact nobody marked", "toy", "contact +")
def _unmarked(case):
    return _net(case, poles=_swap(case.netlist.poles, "contact +", said=""))


@fault("ways", "a wire on the wrong pin", "small", "button A")
def _wrong_pin(case):
    s = case.subject
    leads = {**s.leads, "button A": replace(s.leads["button A"], ways=("IO15",))}
    return case.broken(subject=replace(s, leads=leads))


@fault("limits", "a limit from nowhere", "toy", "switch")
def _no_source(case):
    return _net(case, links=_swap(case.netlist.links, "switch", source=""))


__all__ = ["BASES", "GUN"]


# -- use -------------------------------------------------------------------------------


def _added(case: Case, part: str, x0, x1, y0, y1, z0, z1) -> Case:
    """The case with a block of plastic grown on one part."""
    whole = case.subject.parts[part] + _box(x0, x1, y0, y1, z0, z1)
    return case.broken(subject=case.subject.with_part(part, whole))


@fault("use", "a rim round the lens", "small", "the camera's view", "small-left")
def _rim(case: Case) -> Case:
    from boresight_case.small import layout as L

    x, z = L.NOSE_FRONT_X, L.LENS_Z
    return _added(case, "small-left", x, x + 8, -8, 8, z + 6, z + 9)


@fault("use", "a trigger guard too close", "small", "a finger on the trigger")
def _guard(case: Case) -> Case:
    from boresight_case.small import layout as L

    x = L.HOLE_FRONT_X
    return _added(case, "small-right", x - 3, x + 1, -16, 0, -48, -28)


@fault("use", "a bar over a side button", "small", "a thumb on button A")
def _bar_over(case: Case) -> Case:
    from boresight_case.small import layout as L

    x, z = L.BUTTONS["A"]
    y = L.HALF_W
    return _added(case, "small-left", x - 12, x + 12, y - 1, y + 6, z + 7, z + 11)


@fault("use", "a pinched cable", "small", "the USB cable", "small-right")
def _pinched(case: Case) -> Case:
    from boresight_case.small import layout as L

    x = L.grip_mid_x(-60.0)
    return _added(case, "small-right", x - 3, x + 3, -1, 1.5, -61, -59)


@fault("use", "a web across the cable's end", "small", "the USB cable", "small-left")
def _web(case: Case) -> Case:
    """The groove once stopped 0.7 mm short of the wiring bay."""
    from boresight_case.small import layout as L

    x, z = L.CABLE_PATH[-1][0], L.BAY[3]
    return _added(case, "small-left", x - 3, x + 3, 0, 4, z - 0.5, z)


@fault("use", "a light with no window", "small", "the status light's way out")
def _dark(case: Case) -> Case:
    from boresight_case.small import layout as L

    x, z = L.LIGHT_FROM
    return _added(case, "small-left", x - 5, x + 3, 0, 3, z, z + 1)


@fault("use", "a white light walled in", "small", "the white light's way out")
def _walled(case: Case) -> Case:
    from boresight_case.small import layout as L

    x, z = L.FLASH_AT
    return _added(case, "small-left", x - 3, x + 3, 14, 15, z - 3, z + 3)


@fault("use", "a sight behind the hammer", "small", "the front sight")
def _hidden(case: Case) -> Case:
    from boresight_case.small import layout as L

    return _added(case, "small-left", -92, -86, 0, 10, 5, L.SIGHT_TOP + 1)

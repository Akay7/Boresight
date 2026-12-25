"""The small gun's build plan: the steps its parts list and the README
give, and what each does to the model."""

from __future__ import annotations

from functools import cache

import manifold3d as m3

from boresight_case.buildability.leads import bundle_radius
from boresight_case.buildability.plan import (
    Contact,
    Fill,
    Join,
    Lay,
    Lead,
    Passage,
    Place,
    Plan,
    Step,
    Subject,
    Touch,
)
from boresight_case.buildability.registry import Case
from boresight_case.config import Printer
from boresight_case.contacts import limit
from boresight_case.geom import box
from boresight_case.mesh import to_manifold
from boresight_case.nets import small as small_netlist
from boresight_case.small import layout as L
from boresight_case.small import paths
from boresight_case.small.assembly import (
    LEFT,
    NAME,
    RIGHT,
    SmallGun,
    bare_side_switch,
    bare_trigger_switch,
    build,
    pin_point,
)
from boresight_case.vendor import MX_BELOW, MX_PINS, MX_PLATE

OUTSIDE = ((0.0, 30.0, 0.0),)  # out of the left half's side
SEAMWARD = ((0.0, -40.0, 0.0),)  # out of the open left half
FROM_SEAM = (
    (0.0, -1.0, 0.0),
    (0.0, -1.0, 0.5),
    (0.0, -1.0, -0.5),
    (0.5, -1.0, 0.0),
    (-0.5, -1.0, 0.0),
)

# What the builder reads: the parts list and the README print these words, and
# `plan` gives each what it does.
STEPS = (
    (
        "Print the fit coupon and try a switch in its 14 mm cut-out, then print "
        "both halves. If a switch is tight, file the cut-out: the clearance "
        "setting does not change it."
    ),
    (
        "Flash the ESP32-CAM through its header, before anything is soldered to "
        "it. Then release GPIO0 and power it with 5 V on its 5V pin (an "
        "adapter's 3.3 V browns out here): a new board opens its setup network, "
        "Boresight-XXXX, by itself. Join it, enter your Wi-Fi, save, and check "
        "that the stream shows."
    ),
    (
        "Push the two bare side switches into the left half from outside until "
        "their clips snap, and put their keycaps on. They cannot go in once they "
        "are wired."
    ),
    (
        "On the bench, cut the wires to the lengths in the wiring table. Solder "
        "the header ends of the trigger, button A, button B and GND 1 wires, the "
        "cable's red core to 5V and its black core to GND, and the trigger "
        "switch's two wires (trigger and GND 3). Solder on the side of each pin, "
        "not over its tip, and cut the cable's other cores back."
    ),
    (
        "Lay the board, the trigger switch with its keycap, the cable and the "
        "wires into the left half, propped so that it does not rock on the "
        "keycaps. Fill the two wells round the cable in the grip with hot glue, "
        "level with the seam: that is what holds the cable against a pull."
    ),
    (
        "Solder the loose ends to the side switches' pins, which stand up out of "
        "the open half. Button A: its own wire on one pin, GND 1 and GND 2 on "
        "the other. Button B: its own wire on one pin, GND 2 and GND 3 on the "
        "other. Be quick, and keep the iron off the plastic."
    ),
    (
        "With the cable unplugged, check with a multimeter that IO13, IO14 and "
        "IO15 each connect to GND only while their button is pressed. Nothing "
        "else tests the two side buttons."
    ),
    (
        "Close the halves dry on their pegs, plug the cable in, and check the "
        "stream and the trigger. Then unplug it, hold the trigger, plug it in "
        "and keep holding for 5 seconds: the Boresight-XXXX network must appear. "
        "That is the only way back into a sealed gun."
    ),
    (
        "Open the halves and glue the seam faces only, with 2-part epoxy: stay 2 "
        "mm from the board and switch pockets, and run a thin line 1 mm from the "
        "wire and cable grooves. Close them on the pegs and clamp or tape them "
        "until the glue has cured. Tape round the grip gives small hands a "
        "better hold."
    ),
)


def _end(leads: dict[str, Lead], wire: str, part: str) -> int:
    return leads[wire].parts.index(part)


def _leads(gun: SmallGun) -> dict[str, Lead]:
    board = {"header": "ESP32-CAM"}
    return {
        w.name: Lead(
            (board.get(w.start, w.start), board.get(w.end, w.end)),
            (w.route[0], w.route[-1]),
            w.cut,
            diameter=L.WIRE_D,
            ways=(w.pin,) if w.pin else ("GND",),
        )
        for w in gun.wires
    }


def _passages(gun: SmallGun) -> tuple[Passage, ...]:
    """Every groove, along its length, and every mouth where the wires that
    share a groove go into a side switch's pocket."""
    c = gun.printer.clearance
    halves = (LEFT, RIGHT)
    out = []
    ends = {name: x1 for _, x1, name in L.MOUTHS}
    for name, route in L.ROUTES.items():
        if name == "between":
            continue  # all of it is a mouth
        r = bundle_radius(route["wires"], L.WIRE_D)
        path = list(route["path"])
        if name in ends:  # as far as the recess at its mouth
            path[-1] = (ends[name] - r - 0.1, path[-1][1])
        way = [(x, r + c, z) for x, z in paths.sampled(path, L.MIN_BEND, 1.0)]
        if name == "gnd-3":
            # Out of button B's pocket, under the edge of its plate.
            (x, z), top = path[0], L.SIDE_PLATE_Y - 1.5
            way = [(x, top - r - 0.6, z + 1.0), *(p for p in way if p[2] < z - 0.7)]
        out.append(
            Passage(f"groove {name}", tuple(way), route["wires"], L.WIRE_D, halves)
        )
    z = L.ROUTES["upper"]["path"][-1][1]
    plate = L.SIDE_PLATE_Y - 1.5  # its inner face
    for x0, x1, name in L.MOUTHS:
        wires = L.ROUTES[name]["wires"]
        r = bundle_radius(wires, L.WIRE_D)
        y = plate - r - 0.05
        if name == "upper":  # along the recess, then up into the groove
            turn = x1 - r - 0.1
            path = ((x0 - 1.0, y, z), (turn, y, z), (turn, r + c, z))
        else:  # straight across, from pocket to pocket
            path = ((x0 - 1.0, y, z), (x1 + 1.0, y, z))
        out.append(Passage(f"mouth {name}", path, wires, L.WIRE_D, halves))
    return tuple(out)


def _rooms() -> dict[str, m3.Manifold]:
    """Beyond every switch's pins, for the solder on them."""
    deep = L.PIN_ROOM - 0.2
    out = {
        f"solder on button {n}": box(
            x - 2, x + 4, L.SIDE_PINS_Y - deep, L.SIDE_PINS_Y, z - 5, z + 5
        )
        for n, (x, z) in L.BUTTONS.items()
    }
    end = L.PLATE_X - MX_PLATE - MX_BELOW - MX_PINS
    out["solder on the trigger switch"] = box(
        end - deep, end, -4, 4, L.KEY_Z - 5, L.KEY_Z + 5
    )
    return {n: to_manifold(s) for n, s in out.items()}


def subject(gun: SmallGun) -> Subject:
    parts = {n: to_manifold(p.shape) for n, p in gun.printed.items()}
    parts |= {b.label: to_manifold(b.shape) for b in gun.bought}
    bare = {f"button {n}": to_manifold(bare_side_switch(n).shape) for n in L.BUTTONS}
    bare["trigger switch"] = to_manifold(bare_trigger_switch().shape)
    return Subject(
        NAME,
        parts,
        _leads(gun),
        lead_meshes={
            w.name: to_manifold(gun.extras[f"wire {w.name}"]) for w in gun.wires
        },
        bare=bare,
        contacts=tuple(
            Contact(a, b, "press fit", limit(a, b))
            for a, b in map(sorted, gun.press_fits)
        ),
        passages=_passages(gun),
        rooms=_rooms(),
        printed={n: to_manifold(p.oriented()) for n, p in gun.printed.items()},
    )


def plan(leads: dict[str, Lead]) -> Plan:
    """What each step does."""
    actions = (
        (),
        (),
        (
            Place((LEFT,)),
            *(
                Place((part,), OUTSIDE, clips=part.startswith("button"))
                for part in ("button A", "keycap A", "button B", "keycap B")
            ),
        ),
        (
            Place(("ESP32-CAM",), into="board"),
            Place(("camera",), into="board"),
            Place(("trigger switch",), into="trigger"),
            Place(("keycap",), into="trigger"),
            Place(("cable",), into="cable"),
            Join("cable 5V", 0, "iron"),
            Join("cable GND", 0, "iron"),
            *(
                Join(wire, _end(leads, wire, "ESP32-CAM"), "iron")
                for wire in ("trigger", "button A", "button B", "GND 1")
            ),
            Join("cable 5V", 1, "iron"),
            Join("cable GND", 1, "iron"),
            Join("trigger", _end(leads, "trigger", "trigger switch"), "iron"),
            Join("GND 3", _end(leads, "GND 3", "trigger switch"), "iron"),
        ),
        (
            Place(("@board",), SEAMWARD),
            Place(("@trigger",), SEAMWARD),
            Place(("@cable",), SEAMWARD),
            Lay(tuple(leads), SEAMWARD),
            Fill("the glue wells"),
        ),
        tuple(
            Join(wire, _end(leads, wire, button), "iron", FROM_SEAM)
            for wire, button in (
                ("button A", "button A"),
                ("GND 1", "button A"),
                ("GND 2", "button A"),
                ("GND 2", "button B"),
                ("button B", "button B"),
                ("GND 3", "button B"),
            )
        ),
        tuple(
            Touch(
                f"the {name} pin",
                pin_point(row, pin),
                "probe",
                FROM_SEAM,
                ("ESP32-CAM",),
            )
            for name, (row, pin) in (
                ("IO13", L.PINS["trigger"]),
                ("IO14", L.PINS["button A"]),
                ("IO15", L.PINS["button B"]),
                ("GND", L.PINS["cable GND"]),
            )
        ),
        (Place((RIGHT,), SEAMWARD),),
        (Fill("the seam"),),
    )
    return Plan(NAME, tuple(map(Step, STEPS, actions, strict=True)))


@cache
def case(printer: Printer | None = None) -> Case:
    gun = build(printer or Printer())
    s = subject(gun)
    return Case(s, plan(dict(s.leads)), netlist=small_netlist())

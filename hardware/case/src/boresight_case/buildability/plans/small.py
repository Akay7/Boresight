"""The small gun's build plan: the steps its parts list and its guide
give, and what each does to the model."""

from __future__ import annotations

import math
from functools import cache

import manifold3d as m3
from build123d import Location

from boresight_case.buildability import use
from boresight_case.buildability.leads import bundle_radius
from boresight_case.buildability.plan import (
    Contact,
    Fill,
    Glue,
    Join,
    Lay,
    Lead,
    Passage,
    Place,
    Plan,
    Step,
    Subject,
    Terminal,
    Touch,
    Use,
)
from boresight_case.buildability.registry import Case
from boresight_case.config import Printer
from boresight_case.contacts import limit
from boresight_case.geom import box
from boresight_case.interfaces import Fit
from boresight_case.mesh import to_manifold
from boresight_case.nets import small as small_netlist
from boresight_case.small import body, paths
from boresight_case.small import layout as L
from boresight_case.small.assembly import (
    LEFT,
    NAME,
    RIGHT,
    SmallGun,
    _in_groove,
    bare_side_switch,
    bare_trigger_switch,
    build,
    pin_point,
    terminals,
)
from boresight_case.vendor import (
    DUPONT_BEND,
    DUPONT_LEN,
    ESP32_FLASH_LED,
    ESP32_HEADER,
    ESP32_HEADER_PLASTIC,
    ESP32_RED_LED,
    MX_BELOW,
    MX_PINS,
    MX_PLATE,
    MX_TRAVEL,
    USB_CABLE_D,
)

OUTSIDE = ((0.0, 30.0, 0.0),)  # out of the left half's side
SEAMWARD = ((0.0, -40.0, 0.0),)  # out of the open left half
FROM_SEAM = (
    (0.0, -1.0, 0.0),
    (0.0, -1.0, 0.5),
    (0.0, -1.0, -0.5),
    (0.5, -1.0, 0.0),
    (-0.5, -1.0, 0.0),
)

# What the builder reads: the parts list and small-gun.md print these words, and
# `plan` gives each what it does.
STEPS = (
    (
        "Print the fit coupon (`boresight-case coupon`) and try a switch in its 14 "
        "mm cut-out. If it is tight, file the cut-out: the clearance setting does "
        "not change it. The ESP32-CAM should drop through its frame, and the "
        "camera's square body (8.5 mm) through the hole beside it: the gun's pockets "
        "are the same size. Measure the cable (at most 4.5 mm thick) and the "
        "capacitor (at most 8 mm across and 15 mm long). Then print both halves, and "
        "clean off anything that sags in the two side wells, whose inner ledges "
        "print over air."
    ),
    (
        "Flash the ESP32-CAM before anything is soldered to it: the project's "
        'docs/esp32-cam.md, "Flashing wiring", has the wiring. The USB-serial adapter '
        "needs 3.3 V signals, and 5 V for the board's 5V pin: on an adapter's 3.3 V "
        "the board browns out. Then take the jumper off IO0 and press RST: a new "
        "board opens its setup network, Boresight-XXXX, by itself. Start the server "
        "on your PC with `--host 0.0.0.0` and a `--token` of your own, join the "
        "board's network, and enter your Wi-Fi and the token. The board's red LED "
        "then stays on, or flashes once a second. Three flashes and a pause mean a "
        "wrong setting, most often the token."
    ),
    (
        "Push the two bare side switches into the left half from outside, each with "
        "its two pins toward the top of the gun, until their clips snap, and put "
        "their keycaps on. Button A is the one nearer the nose. They cannot go in "
        "once they are wired."
    ),
    (
        "On the bench, first cut the USB cable, keep the end with the plug, and "
        "strip 40 mm of its jacket. Cut the braid and every core but red and black "
        "back to the jacket. Hold the bare ends apart, plug it in, and check with a "
        "multimeter that red is +5 V against black: colours can be wrong, so go by "
        "the meter. Unplug it. Cut the wires to the lengths in the wiring table. "
        "Solder the header ends of the trigger, button A, button B and GND 1 wires, "
        "with GND 1 on the GND beside IO0; the cable's red core to 5V and its black "
        "core to the GND beside 5V; and the trigger switch's two wires (trigger and "
        "GND 3). Leave the GND beside U0T alone: on some boards it is the reset. "
        "Solder on the side of each pin, not over its tip. Then solder the "
        "capacitor's legs to the same two pins as the cable, the leg beside its "
        "stripe to GND and the other to 5V, each inside a piece of the wire's "
        "insulation. The wrong way round, it can burst."
    ),
    (
        "Put no memory card in the board: it would stick out into the plastic. Stick "
        "the 1 mm foam on the card slot and fold the camera flat over it, the lens "
        "forward. Lay the board into the left half with its antenna down, evenly; "
        "the ring round the lens goes into its hole in the nose. Lay in the trigger "
        "switch, its pins up, with its keycap, then the cable, and each wire in its "
        "groove; GND 2 goes between the two side switches. Prop the half so that it "
        "does not rock on the keycaps. The capacitor goes into the round pocket "
        "behind the board; wrap a thinner one in tape until it does not rattle. Wrap "
        "a cable thinner than 4 mm in tape where it crosses the two wells in the "
        "grip. Fill the wells with hot glue, level with the seam: that is what holds "
        "the cable against a pull. Use a low-temperature glue gun, let the glue "
        "cool, and trim it flush."
    ),
    (
        "Solder the loose ends to the side switches' pins, which stand up out of the "
        "open half. Button A: its own wire on one pin, GND 1 and GND 2 on the other. "
        "Button B: its own wire on one pin, GND 2 and GND 3 on the other. Be quick, "
        "and keep the iron off the plastic."
    ),
    (
        "With the cable unplugged, put a multimeter's black probe on the GND beside "
        "5V. IO13, IO14 and IO15 must each connect to it only while their button is "
        "pressed. 5V, 3V3, VCC and IO0 must never connect to it; the capacitor may "
        "make 5V beep for a moment. IO12 must not connect to IO13."
    ),
    (
        "Close the halves dry on their pegs and plug the cable into a 5 V charger that "
        "gives at least 1 A, not into a computer. Let it run for 10 minutes: the "
        "server's log must name the gun and not lose it, and the trigger must fire. "
        "Press each side button three times and open "
        "`http://localhost:7331/sessions?token=` with your token added, on the PC: "
        "under `buttons`, `a` and `b` must both say 3. Then unplug the gun, hold the "
        "trigger, plug it in and keep holding until the Boresight-XXXX network "
        "appears, about 10 seconds. That is the only way back into a sealed gun."
    ),
    (
        "Glue the gun only when steps 7 and 8 have passed: it does not open again. "
        "Open the halves, roughen the seam faces with fine sandpaper and wipe them "
        "clean. Glue the seam faces only, with 2-part epoxy: stay 2 mm from the "
        "board and switch pockets, and run a thin line 1 mm from the wire and cable "
        "grooves. Close them on the pegs and clamp or tape them for as long as the "
        "glue's packet says. Tape round the grip gives small hands a better hold."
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
            diameter=w.diameter,
            ways=(w.pin,) if w.pin else ("GND",),
            path=w.length,
        )
        for w in gun.wires
    }


def _passages(gun: SmallGun) -> tuple[Passage, ...]:
    """Every groove, along its length, and every mouth where the wires that
    share a groove go into a side switch's pocket."""
    c = gun.printer.clearance
    # How many wires really run in each groove: those that pass its middle.
    count = {}
    for name in L.ROUTES:
        line = _in_groove(name, Fit.of(gun.printer))
        middle = line[len(line) // 2]
        count[name] = sum(
            any(math.dist(p, middle) < 0.01 for p in w.route) for w in gun.wires
        )
    halves = (LEFT, RIGHT)
    out = []
    ends = {name: x1 for _, x1, name in L.MOUTHS}
    for name, route in L.ROUTES.items():
        if name == "between":
            continue  # all of it is a mouth
        r = bundle_radius(count[name], L.WIRE_D)
        path = list(route["path"])
        if name in ends:  # as far as the recess at its mouth
            path[-1] = (ends[name] - r - 0.1, path[-1][1])
        way = [(x, r + c, z) for x, z in paths.sampled(path, L.MIN_BEND, 1.0)]
        if name == "gnd-3":
            # Out of button B's pocket, through the recess below it.
            (x, z), down = path[0], -r - 0.1
            way = [p for p in way if p[2] < z - 0.7]
            way = [(x, down, z + 2.5), (way[0][0], down, way[0][2]), *way]
        out.append(Passage(f"groove {name}", tuple(way), count[name], L.WIRE_D, halves))
    z = L.ROUTES["upper"]["path"][-1][1]
    plate = L.SIDE_PLATE_Y - 1.5  # its inner face
    for x0, x1, name in L.MOUTHS:
        wires = count[name]
        r = bundle_radius(wires, L.WIRE_D)
        y = plate - r - 0.05
        if name == "upper":  # along the recess, then up into the groove
            turn = x1 - r - 0.1
            path = ((x0 - 1.0, y, z), (turn, y, z), (turn, r + c, z))
        else:  # straight across, from pocket to pocket
            path = ((x0 - 1.0, y, z), (x1 + 1.0, y, z))
        out.append(Passage(f"mouth {name}", path, wires, L.WIRE_D, halves))
    return tuple(out)


SOLDER = 1.3  # what a joint stands beyond its pin, whatever room it is given


def _rooms() -> dict[str, m3.Manifold]:
    """Beyond every switch's pins, for the solder on them, and for a Dupont
    plug on each header pin that a wire goes to."""
    deep = SOLDER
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
    # From just past the pin's tip, which the plug takes in, to its wire's bend.
    end = L.BOARD_BACK_X - ESP32_HEADER_PLASTIC - DUPONT_LEN - DUPONT_BEND
    for row, pin in sorted(set(L.PINS.values())):
        x, y, z = pin_point(row, pin)
        name = f"a plug on {ESP32_HEADER[row][pin - 1]}, row {row:+d}"
        out[name] = box(end, x - 0.6, y - 1.3, y + 1.3, z - 1.27, z + 1.27)
    return {n: to_manifold(s) for n, s in out.items()}


def _light() -> tuple[tuple[float, float, float], ...]:
    """From the board's red light, up to its window's mouth, and out."""
    led = (body.board_location() * Location(ESP32_RED_LED)).position
    (x, z), (dx, dz) = L.LIGHT_FROM, L.LIGHT_WAY
    return (tuple(led), (x, 0.0, z), (x + 12 * dx, 0.0, z + 12 * dz))


def _flash() -> tuple[tuple[float, float, float], ...]:
    """From the board's white light, sideways to its window, and out."""
    led = (body.board_location() * Location(ESP32_FLASH_LED)).position
    x, z = L.FLASH_AT
    return (tuple(led), (x - 0.2, 12.0, z), (x, L.HALF_W + 2.0, z))


def _uses(gun: SmallGun) -> tuple[Use, ...]:
    """What a child, an eye, the camera and the cable need."""
    lens = (L.LENS_FRONT_X, 0.0, L.LENS_Z)
    out = [
        Use(
            "the camera's view",
            use.view("ov2640", lens),
            L.VIEW_SPARE_DEG - 1.0,
            30.0,
            "degrees to spare each way",
            ("camera",),
        ),
        Use(
            "a finger on the trigger",
            use.across((L.KEYCAP_FACE_X, 0.0, L.KEY_Z), MX_TRAVEL),
            use.CHILD_FINGER + use.FINGER_SPARE,
            30.0,
            "mm for its thickness",
            ("keycap", "trigger switch"),
        ),
    ]
    for n, (x, z) in L.BUTTONS.items():
        top = (x, L.SIDE_TOP_Y, z)
        space = use.pressing(top, 1, MX_TRAVEL)
        cap = (f"keycap {n}", f"button {n}")
        name = f"a thumb on button {n}"
        out.append(Use(name, space, use.THUMB, 30.0, "mm for its width", cap))
    path = paths.sampled(L.CABLE_PATH, L.CABLE_BEND, 2.0)
    x, z = path[0]
    lean = math.tan(L.GRIP_LEAN)
    # On out of the grip at one end, and well into the wiring bay at the other.
    (x1, z1), (x2, z2) = path[-2:]
    k = 3.0 / math.dist((x1, z1), (x2, z2))
    bay = (x2 + k * (x2 - x1), z2 + k * (z2 - z1))
    way = ((x - 30.0 * lean, z - 30.0), *path, bay)
    out += [
        Use(
            "the USB cable",
            use.along(way),
            USB_CABLE_D - 0.2,  # its soft jacket is squeezed a little, to hold it
            8.0,
            "mm for its thickness",
            ("cable", "ESP32-CAM", "capacitor"),
        ),
        Use(
            "the front sight, through the rear notch",
            use.sight_line(L.SIGHT_TOP, -400.0, -60.0, 2 * L.SIGHT_HALF_TOP + 1.0),
            3.0,
            8.0,
            "mm of it in sight, its whole width",
        ),
        Use(
            "the status light's way out",
            use.beam(_light()),
            2.0,
            6.0,
            "mm for the beam's width",
            ("ESP32-CAM",),
        ),
        Use(
            "the white light's way out",
            use.beam(_flash()),
            2.0,
            6.0,
            "mm for the beam's width",
            ("ESP32-CAM",),
        ),
    ]
    return tuple(out)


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
        terminals=tuple(Terminal(*t) for t in terminals()),
        glues={
            "the glue wells": Glue((LEFT, "cable")),
            "the seam": Glue((LEFT, RIGHT), last=True),
        },
        tests={
            "the IO13 pin": ("trigger", "GND 3", "GND 2", "GND 1"),
            "the IO14 pin": ("button A", "GND 1"),
            "the IO15 pin": ("button B", "GND 2", "GND 1"),
            # For a bridge between two pins: with every joint made.
            **{
                f"the {pin} pin": ("cable 5V", "cable GND", "GND 1", "trigger")
                for pin in ("GND", "5V", "3V3", "VCC", "IO0", "IO12")
            },
        },
        rooms=_rooms(),
        uses=_uses(gun),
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
            Place(("capacitor",), into="board"),
            Join("cable 5V", 0, "iron"),
            Join("cable GND", 0, "iron"),
            *(
                Join(wire, _end(leads, wire, "ESP32-CAM"), "iron")
                for wire in ("trigger", "button A", "button B", "GND 1")
            ),
            Join("cable 5V", 1, "iron"),
            Join("cable GND", 1, "iron"),
            # Its legs are its own: at the can they come joined.
            Join("capacitor +", 0, "iron"),
            Join("capacitor -", 0, "iron"),
            Join("capacitor +", 1, "iron"),
            Join("capacitor -", 1, "iron"),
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
                ("5V", L.PINS["cable 5V"]),
                ("3V3", (-1, 1)),
                ("VCC", (-1, 5)),
                ("IO0", (-1, 3)),
                ("IO12", (+1, 3)),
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

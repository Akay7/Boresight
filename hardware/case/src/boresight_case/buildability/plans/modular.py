"""The modular gun's build plan, for any configuration: the best order its
parts allow today, and what a user does to the finished gun.

It is not a promise that the gun can be built: where the best order still
fails, the checks say so, and `known_faults.toml` lists it.
"""

from __future__ import annotations

import math
from functools import lru_cache

import manifold3d as m3
from build123d import Vector

from boresight_case import layout as G
from boresight_case import nets
from boresight_case.assembly import Assembly, barrel_name, build
from boresight_case.buildability import use
from boresight_case.buildability.plan import (
    Action,
    Apply,
    Contact,
    Drive,
    Held,
    Join,
    Lay,
    Lead,
    Loose,
    Offer,
    Pad,
    Passage,
    Place,
    Plan,
    Step,
    Subject,
    Take,
    Touch,
    Use,
    Vec,
)
from boresight_case.buildability.registry import Case
from boresight_case.config import Config
from boresight_case.contacts import limit
from boresight_case.geom import box, cylinder
from boresight_case.mesh import to_manifold
from boresight_case.optics import FOV_MARGIN_DEG
from boresight_case.parts import carriers, drawers, kits
from boresight_case.parts.grip import contact_locations
from boresight_case.vendor import HOLDERS, JST_XH, PERFBOARD_T, TP4056
from boresight_case.wiring import leads as lead_table

FAR = 130.0


def _out(*legs: Vec) -> tuple[Vec, ...]:
    return legs


def _v(v: Vector, by: float) -> Vec:
    return (v.X * by, v.Y * by, v.Z * by)


REAR: Vec = (-FAR, 0.0, 0.0)
AHEAD: Vec = (FAR, 0.0, 0.0)
LEFT: Vec = (0.0, 60.0, 0.0)
RIGHT: Vec = (0.0, -60.0, 0.0)
UP: Vec = (0.0, 0.0, 60.0)
DOWN: Vec = (0.0, 0.0, -90.0)
OUT_OF_GRIP = _v(G.GRIP_D, 120.0)
SIDES = ((0.0, 1.0, 0.0), (0.0, -1.0, 0.0))


# -- the gun as the checks see it ------------------------------------------------------


def _middle(m: m3.Manifold, face: str = "") -> Vec:
    """The middle of a part's box, or of one of its faces (`-x`, `+z`)."""
    b = m.bounding_box()
    at = [(b[i] + b[i + 3]) / 2 for i in range(3)]
    if face:
        i = "xyz".index(face[1])
        at[i] = b[i] if face[0] == "-" else b[i + 3]
    return tuple(at)


FEEDBACK_BOARD = {
    "vibration": "vibration motor driver",
    "solenoid": "MOSFET module",
    "lra": "LRA driver",
}


def _leads(cfg: Config, a: Assembly, parts: dict[str, m3.Manifold]) -> dict[str, Lead]:
    ends: dict[str, tuple[tuple[str, str], tuple[Vec, Vec]]] = {}
    # The battery lead's two wires: the front contact is the farther one.
    contact = max(
        (tuple(loc.position) for loc in contact_locations()),
        key=lambda p: math.dist(p, a.leads["battery lead"][-1]),
    )
    ends["battery lead"] = (
        ("spring contact -", "battery socket"),
        (contact, a.leads["battery lead"][-1]),
    )
    sockets = {
        "trigger lead": ("trigger switch", "trigger socket"),
        "feedback lead": (FEEDBACK_BOARD.get(cfg.feedback, ""), "feedback socket"),
        "buttons lead": ("button perfboard", "buttons socket"),
        "board lead": ("esp32-cam socket", "hub plug"),
        "Pi signal lead": ("pi signal socket", "Pi signal plug"),
        "Pi power lead": ("pi power socket", "power plug"),
    }
    for name, points in a.leads.items():
        if name in sockets:
            ends[name] = (sockets[name], (points[0], points[-1]))
    if cfg.board == "esp32-cam":
        ends["debug lead"] = (
            ("debug plug", "debug board"),
            (_middle(parts["debug plug"], "-x"), _middle(parts["debug board"], "-z")),
        )
    plug = (JST_XH[1], JST_XH[0], 8.4)
    return {
        lead.name: Lead(
            *ends[lead.name],
            lead.length,
            wires=min(7, len([p for p in lead.pins if p != "nc"])),
            diameter=1.4,
            plug=((1.4, 1.4, 6.0), plug),
            ways=lead.pins,
        )
        for lead in lead_table(cfg)
    }


def _ribbon(cfg: Config, a: Assembly) -> Lead:
    """The Pi's camera ribbon. Its two connectors are not modelled: the
    Pi's is taken at the middle of its camera end, the camera's at the
    middle of its board's lower edge, on its back."""
    camera = a.bought_by_label()["camera"].shape.bounding_box()
    dx = (cfg.barrels - 1) * G.BARREL_LEN
    pi = (G.PI_X0 + 65.0 + dx, G.PI_PCB_Y - 2.6, G.PI_Z0 + 15.0)
    return Lead(
        ("Pi Zero 2 W", "camera"),
        (pi, (camera.min.X + 1.0, 0.0, camera.min.Z + 1.0)),
        38.0,
        flat=True,
        ways=(),
    )


def _held(cfg: Config, a: Assembly, parts: dict[str, m3.Manifold]) -> tuple[Held, ...]:
    front = _v(G.GRIP_F, 2.0)
    back = _v(G.GRIP_F, -2.0)
    out = [
        Held(name, name, (front, back))
        for name in (
            "spring contact +",
            "spring contact -",
            "flat contact +",
            "flat contact -",
        )
    ]
    if cfg.power in ("aa", "aaa", "18650"):
        out.append(Held("cell holder", "cell holder", ((0, 2.0, 0), (0, -2.0, 0))))
    if cfg.mechanism == "button":
        # Its spring pushes it forward: something must stop it at once.
        out.append(Held("button-plunger", "button-plunger", ((1.5, 0.0, 0.0),)))
    if cfg.board == "esp32-cam":
        # Loose, either one lets the aim wander.
        out.append(Held("ESP32-CAM", "ESP32-CAM", ((0, 0.6, 0), (0, -0.6, 0))))
        ways = ((0, 0.6, 0), (0, -0.6, 0), (0, 0, 0.6), (0, 0, -0.6), (0.6, 0, 0))
        out.append(Held("camera", "camera", ways))
    if cfg.board == "pi-zero-2w":
        dx = (cfg.barrels - 1) * G.BARREL_LEN
        x0, x1 = kits.CLAMP_X
        z = kits.CLAMP_Z[1] + 2.0  # a 4 mm cable lying on the bar
        cable = cylinder((x0 + dx, -6.0, z), (1, 0, 0), 2.0, x1 - x0)
        out.append(
            Held(
                "a USB cable in the clamp",
                "",
                ((0.0, 0.0, 0.8),),
                to_manifold(cable),
            )
        )
    return tuple(out)


def _passages(cfg: Config) -> tuple[Passage, ...]:
    if cfg.power not in ("aa", "aaa", "18650"):
        return ()
    # From the holder's top end, past the stop plate, to the contacts:
    # each wire along the front of the holder.
    top = drawers.BASE_S - HOLDERS[cfg.power][0]
    ways = []
    for sign, y in (("+", 4.0), ("-", -4.0)):
        path = tuple(
            tuple(G.grip_point(s, 9.0, y)) for s in (top - 6.0, top - 2.0, top - 0.5)
        )
        ways.append(
            Passage(f"the holder's {sign} wire", path, 1, 1.4, (f"drawer-{cfg.power}",))
        )
    return tuple(ways)


def _pads(parts: dict[str, m3.Manifold]) -> tuple[Pad, ...]:
    """The hub's sockets, each with its nearest pin at the perfboard."""
    out = []
    for s in carriers.SOCKETS:
        if s.down:
            y = carriers._down_y(s) + 1.25
            at = (s.x, y, carriers.BOARD_Z[0])
        else:
            at = (s.x, carriers.BOARD_FRONT + PERFBOARD_T / 2, s.z)
        out.append(Pad(f"{s.lead} socket", at, "hub perfboard"))
    return tuple(out)


HEADER = 7.0  # a JST-XH header alone, over the board; the model has its plug on


def _bare(parts: dict[str, m3.Manifold]) -> dict[str, m3.Manifold]:
    """The hub's sockets without their plugs, as the board goes in."""
    out = {}
    for s in carriers.SOCKETS:
        name = f"{s.lead} socket"
        x0, y0, z0, x1, y1, z1 = parts[name].bounding_box()
        if s.down:
            z0 = max(z0, z1 - HEADER)
        else:
            y0 = max(y0, y1 - HEADER)
        size = [x1 - x0, y1 - y0, z1 - z0]
        out[name] = m3.Manifold.cube(size).translate([x0, y0, z0]) ^ parts[name]
    return out


def _rooms(a: Assembly, covers: bool) -> dict[str, m3.Manifold]:
    """Outside the right-hand covers: nothing sharp stands out there by
    more than 2 mm."""
    if not covers:
        return {}
    y = min(
        p.shape.bounding_box().min.Y
        for n, p in a.printed.items()
        if n.startswith("skin-") and "-right" in n
    )
    outside = box(-200, 300, y - 40, y - 2.0, -160, 60)
    return {"the hand, outside the right covers": to_manifold(outside)}


def _uses(cfg: Config) -> tuple[Use, ...]:
    """What the camera and the charger's plug need."""
    dx = (cfg.barrels - 1) * G.BARREL_LEN
    x, y, z = kits.lens_centre(cfg.camera)
    esp32 = cfg.board == "esp32-cam"
    out = [
        Use(
            "the camera's view",
            use.view(cfg.camera, (x + dx, y, z)),
            (kits.NOSE_VIEW_SPARE_DEG if esp32 else FOV_MARGIN_DEG) - 1.0,
            20.0,
            "degrees to spare each way",
            ("camera",),
        )
    ]
    if cfg.power == "18650":
        down = tuple(_v(G.GRIP_D, 1.0))
        out.append(
            Use(
                "a USB-C plug in the charging port",
                use.usb_c(charging_port(), down, 90.0),
                0.25,
                3.0,
                "mm clear round it",
                ("charger",),
            )
        )
    return tuple(out)


def subject(cfg: Config, covers: bool = True) -> Subject:
    a = build(cfg, with_skins=covers)
    parts = {n: to_manifold(p.shape) for n, p in a.printed.items()}
    parts |= {b.label: to_manifold(b.shape) for b in a.bought}
    leads = _leads(cfg, a, parts)
    if cfg.board == "pi-zero-2w":
        leads["camera ribbon"] = _ribbon(cfg, a)
    printed = {}
    for p in a.printed.values():
        if p.part not in printed:
            printed[p.part] = to_manifold(p.oriented())
    return Subject(
        f"modular {cfg.name}" + ("" if covers else " bench"),
        parts,
        leads,
        bare=_bare(parts),
        sockets=frozenset(f"{s.lead} socket" for s in carriers.SOCKETS),
        contacts=tuple(
            Contact(x, y, "press fit", limit(x, y))
            for x, y in map(sorted, a.press_fits)
            if x in parts and y in parts
        ),
        passages=_passages(cfg),
        held=_held(cfg, a, parts),
        pads=_pads(parts),
        rooms=_rooms(a, covers),
        uses=_uses(cfg),
        printed=printed,
    )


# -- the steps -------------------------------------------------------------------------


class _Builder:
    """Writes the steps for one configuration."""

    def __init__(self, cfg: Config, s: Subject, covers: bool) -> None:
        self.cfg, self.s, self.covers = cfg, s, covers
        self.steps: list[Step] = []
        self.dx = (cfg.barrels - 1) * G.BARREL_LEN

    def step(self, text: str, *actions: Action) -> None:
        self.steps.append(Step(" ".join(text.split()), actions))

    def bench(self, group: str, *parts: str) -> tuple[Place, ...]:
        """Parts put together on the open bench, where a hand turns them
        any way it likes: only their fit is checked."""
        return tuple(Place((p,), into=group) for p in parts)

    def end(self, lead: str, part: str) -> int:
        return self.s.leads[lead].parts.index(part)

    def join(self, lead: str, part: str, tool: str, *ways: Vec) -> Join:
        return Join(lead, self.end(lead, part), tool, ways)

    def bolt(self, name: str) -> tuple[Action, ...]:
        also = (f"washer, {name}", f"nut, {name}")
        head: Vec = (0.0, 1.0, 0.0)
        nut: Vec = (0.0, -1.0, 0.0)
        if self.covers:
            return (Drive(name, also, "hex key 2.5", head),)
        collars = tuple(
            Place((f"collar, {name}, {side}",), _out(way))
            for side, way in (("left", LEFT), ("right", RIGHT))
        )
        return (*collars, Drive(name, also, "hex key 2.5", head, "wrench 5.5", nut))

    # -- modules --

    def trigger(self) -> None:
        cfg = self.cfg
        house = f"trigger-housing-{cfg.mechanism}"
        plate = f"switch-plate-{cfg.trigger}"
        solder = self.join("trigger lead", "trigger switch", "iron")
        lever = cfg.mechanism == "bolt"
        # The plate slides in empty from the top: with the switch in it, it
        # does not pass the slot. The switch waits below, behind or ahead of
        # it, and is pressed into it afterwards.
        back = -10.0 if lever else 12.0 if cfg.trigger == "mx" else 10.0
        self.step(
            f"""Trigger, 1. Solder the trigger lead to the switch's two pins.
            Put the switch loose into the {"blade" if lever else "button"}'s
            housing from below, held {"back" if lever else "forward"}, slide the
            empty switch plate into its slot from the top, and press the switch
            {"forward" if lever else "back"} into the plate until it clicks.""",
            Place((house,), into="trigger"),
            solder,
            Loose(
                "trigger switch",
                (back, 0.0, 0.0),
                _out((-back, 0.0, 0.0), DOWN) if lever else _out(DOWN),
                "trigger",
            ),
            Place((plate,), _out(UP), "trigger"),
            Place(("trigger switch",), _out((back, 0.0, 0.0)), "trigger"),
        )
        if lever:
            self.step(
                """Trigger, 2. Press a plain M3 nut into the housing's right
                boss. Work the blade in from below with the spring on its
                spigot, and drive the pivot bolt (M3 x 12) in from the left.
                Drop the lock nut into its slot in the front block and turn the
                stop screw (M3 x 12) into it from below.""",
                *self.bench("trigger", "nut, pivot bolt", "return spring"),
                Place(("trigger-blade",), _out(DOWN), "trigger"),
                Place(("pivot bolt",), _out(LEFT), "trigger"),
                *self.bench("trigger", "lock nut, stop screw"),
                Place(("stop screw",), _out((0.0, 0.0, -40.0)), "trigger"),
            )
        else:
            self.step(
                """Trigger, 2. Press a plain M3 nut into the housing's right
                boss. Put the button in from below with the spring on its
                spigot, and drive the guide bolt (M3 x 12) in from the left,
                under the button's tongue. Drop the lock nut into its slot and
                turn the stop screw (M3 x 12) into it from the front, through
                the hole in the button's pad.""",
                *self.bench("trigger", "nut, guide bolt", "return spring"),
                Place(("button-plunger",), _out((0.0, 0.0, -60.0)), "trigger"),
                Place(("guide bolt",), _out(LEFT), "trigger"),
                *self.bench("trigger", "lock nut, stop screw", "stop screw"),
            )

    def hub(self) -> None:
        on_board = [
            p
            for p in (
                "power switch",
                "power LED",
                "status LED",
                "regulator",
                "ideal diode",
                *(f"{s.lead} socket" for s in carriers.SOCKETS),
                "5 V and GND test pins",
                "solenoid fuse",
            )
            if p in self.s.parts
        ]
        self.step(
            """Hub, 1. Cut the perfboard to 40 x 32 mm and solder the hub's
            parts to it, following the hub's connections in the
            parts list.""",
            *self.bench("hub board", "hub perfboard", *on_board),
        )
        off = (0.0, -7.5, 0.0)
        self.step(
            """Hub, 2. Press a plain M3 nut into the receiver's floor, over the
            trigger bolt's hole. Drop the two M2.5 nuts into the hub plate's
            bosses and slide the bare plate into the receiver's left rails from
            the rear. Bring the board in from the rear, 7 to 8 mm further in
            than its place, push it onto the plate, and fit its two M2.5
            screws.""",
            Place(("receiver",)),
            Place(("nut, trigger bolt",)),
            Place(("nut, hub screw 1",), into="hub plate"),
            Place(("nut, hub screw 2",), into="hub plate"),
            Place(("hub",), into="hub plate"),
            Place(("@hub plate",), _out(REAR)),
            Place(("@hub board",), _out(off, REAR)),
            *(
                Drive(f"hub screw {i}", (), "hex key 2", (0.0, -1.0, 0.0))
                for i in (1, 2)
            ),
        )

    def runs(self) -> None:
        """What fills the rest of the receiver's left rails, from the front."""
        cfg = self.cfg
        if cfg.buttons:
            self.step(
                """Buttons. Solder Start, Select and the buttons lead to their
                small perfboard, screw it to the button panel, and slide the
                panel into the left rails from the front. Plug its lead into
                the hub's buttons socket.""",
                *self.bench(
                    "buttons",
                    "button-panel",
                    "nut, button screw",
                    "button perfboard",
                    "button screw",
                    "Start button",
                    "Select button",
                ),
                self.join("buttons lead", "button perfboard", "iron"),
                Place(("@buttons",), _out(AHEAD)),
                Lay(("buttons lead",)),
                self.join("buttons lead", "buttons socket", "fingers", (0, -1, 0)),
            )
        left = [n for n in self.s.parts if n.startswith("spacer-") and "left" in n]
        self.step(
            "Slide the left-hand spacer into the left rails from the front.",
            *(Place((n,), _out(AHEAD)) for n in left),
        )

    def nose(self) -> None:
        cfg = self.cfg
        ring = [f"skin-{cfg.style}-muzzle"] if self.covers else []
        self.step(
            """Nose, 1. Put no memory card in the ESP32-CAM. Stick the 1 mm foam on
            its card slot and fold the camera flat over it. Hold the board
            lengthwise, its camera end first and the lens toward the gun's right
            side, and push it into the nose from behind. Once the camera end is past
            the narrow part, turn the board upright, the lens forward and the
            antenna down, and press it between its guides against its stops. It goes
            in before the debug board, or not at all.""",
            Place(("nose-esp32-cam",), into="nose"),
            Place(("ESP32-CAM", "camera"), _out((-70.0, 0.0, 0.0)), "nose"),
        )
        self.step(
            """Nose, 2. Solder the socket, the BOOT button and the debug lead to
            the debug board, and the capacitor under it. Fit the board under the
            nose's top with its M2.5 screw. Push the debug plug onto header row
            -1, pins 3 to 8, and the board lead's plug onto row +1, pins 1 to
            6. Push the light guide into its hole from outside.""",
            *self.bench("debug", "debug board", "debug socket", "BOOT button"),
            self.join("debug lead", "debug board", "iron"),
            *self.bench("nose", "nut, debug board screw"),
            Place(
                ("@debug",),
                _out((0.0, 0.0, -7.0), (-3.0, 0.0, 0.0), (0.0, 0.0, -7.0), (-70, 0, 0)),
                "nose",
            ),
            *self.bench("nose", "debug board screw", "capacitor"),
            Place(("debug plug",), _out((-70.0, 0.0, 0.0)), "nose"),
            self.join("debug lead", "debug plug", "iron"),
            Lay(("debug lead",), into="nose"),
            Place(("hub plug",), _out((-70.0, 0.0, 0.0)), "nose"),
            self.join("board lead", "hub plug", "iron"),
            Place(("light guide",), _out(UP), "nose"),
        )
        self.step(
            """Nose, 3. Slide the sleeve in from behind, over both plugs, the
            board lead through its middle."""
            + (" Slide the muzzle ring onto the nose from behind." if ring else ""),
            Place(("nose-sleeve",), _out((-70.0, 0.0, 0.0)), "nose"),
            *(Place((r,), _out((-90.0, 0.0, 0.0)), "nose") for r in ring),
        )

    def grip(self) -> None:
        self.step(
            """Grip, 1. Solder the battery lead to the two spring contacts and
            fit them under the bay's ceiling. Drop a plain M3 nut into the
            slot at the bottom of the grip's front. Put the trigger into its
            pocket from the front.""",
            Place(("grip",), into="grip"),
            Place(("spring contact +",), _out(OUT_OF_GRIP), "grip"),
            Place(("spring contact -",), _out(OUT_OF_GRIP), "grip"),
            self.join("battery lead", "spring contact -", "iron"),
            *self.bench("grip", "nut, thumbscrew"),
            Place(("@trigger",), _out((80.0, 0.0, 0.0)), "grip"),
        )
        apart = (0.0, 0.0, -20.0)
        self.step(
            """Grip, 2. Hold the grip about 20 mm under the receiver and plug
            the battery lead and the trigger lead into the hub from below. Push
            the grip home, and drive the trigger bolt (M3 x 12) in from below,
            behind the trigger, into the nut on the receiver's floor.""",
            Offer("grip", apart),
            self.join("battery lead", "battery socket", "tweezers", (0, 0, -1)),
            self.join("trigger lead", "trigger socket", "tweezers", (0, 0, -1)),
            Place(("@grip",), _out(DOWN)),
            Lay(("battery lead", "trigger lead")),
            Drive("trigger bolt", (), "hex key 2.5", (0.0, 0.0, -1.0)),
        )

    def feedback(self) -> None:
        cfg = self.cfg
        if cfg.feedback == "none":
            return
        board = FEEDBACK_BOARD[cfg.feedback]
        device = {"vibration": "vibration motor", "solenoid": "solenoid", "lra": "LRA"}[
            cfg.feedback
        ]
        mine = [
            n
            for n in self.s.parts
            if n.startswith((f"feedback-{cfg.feedback}", device, board, "strap"))
            or n in ("solenoid-strap", "MOSFET screw")
            or n.startswith(("nut, strap", f"nut, {board}", "nut, MOSFET"))
        ]
        mine = [n for n in mine if n != "solenoid fuse"]  # on the hub's board
        carrier = f"feedback-{cfg.feedback}"
        mine.sort(key=lambda n: (n != carrier, not n.startswith("nut"), n))
        self.step(
            """Feedback. Fit the device and its driver to the carrier and
            solder the feedback lead to the driver. Slide the carrier into the
            right rails from the front, before anything closes the front port,
            its lead first, and push the lead's plug into the hub's feedback
            socket with tweezers from the rear.""",
            *self.bench("feedback", *mine),
            self.join("feedback lead", board, "iron"),
            Place(("@feedback",), _out(AHEAD)),
            Lay(("feedback lead",)),
            self.join("feedback lead", "feedback socket", "tweezers", (-1, 0, 0)),
        )

    def front_esp32(self) -> None:
        cfg = self.cfg
        for k in range(cfg.barrels):
            self.step(
                f"Push {'the barrel' if k == 0 else 'the second barrel'} into the "
                f"port ahead of it.",
                Place((barrel_name(k),), _out(AHEAD)),
            )
        self.step(
            """Lead the board lead back through the gun to the receiver, push
            the nose into the last port, and push the lead's plug into the
            hub's esp32-cam socket through the receiver's right-hand
            window.""",
            Place(("@nose",), _out(AHEAD)),
            Lay(("board lead",)),
            self.join(
                "board lead",
                "esp32-cam socket",
                "tweezers",
                (0, -1, 0),
                (-0.35, -1, 0.35),
            ),
        )

    def front_pi(self) -> None:
        cfg = self.cfg
        self.step(
            """Pi, 1. Stick the heatsink on the processor. Press the Pi onto the
            sled's pegs, plug the signal lead onto the header's odd pins 1 to
            19 and the ribbon into the Pi, and press the retainer onto both,
            before they go into the barrel.""",
            Place(("sled-pi-zero-2w",), into="pi"),
            Place(("Pi Zero 2 W",), _out(RIGHT), "pi"),
            Place(("heatsink",), _out(RIGHT), "pi"),
            Place(("Pi signal plug",), _out(RIGHT), "pi"),
            self.join("Pi signal lead", "Pi signal plug", "iron"),
            self.join("camera ribbon", "Pi Zero 2 W", "fingers"),
            Place(("pi-retainer",), _out(RIGHT), "pi"),
        )
        last = barrel_name(cfg.barrels - 1)
        for k in range(cfg.barrels - 1):
            self.step(
                "Push the first barrel into the receiver's port.",
                Place((barrel_name(k),), _out(AHEAD)),
            )
        self.step(
            f"""Pi, 2. Press a plain M3 nut into the barrel's boss ahead of its
            window. Slide the sled, the Pi and the retainer into the
            {"last " if cfg.barrels > 1 else ""}barrel from its muzzle, together.
            Screw the camera to its module, plug the ribbon into it, and push
            the module into the muzzle.""",
            Place((last,), into="front"),
            Place(("nut, clamp",), into="front"),
            Place(("@pi",), _out(AHEAD), "front"),
            Place(("camera-pi",), into="camera"),
            Place(("camera",), _out((-60.0, 0.0, 0.0)), "camera"),
            Offer("camera", (20.0, 0.0, 0.0)),
            self.join("camera ribbon", "camera", "fingers"),
            Place(("@camera",), _out(AHEAD), "front"),
            Lay(("camera ribbon",), into="front"),
        )
        self.step(
            """Pi, 3. Push the barrel into its port, leading the signal lead and
            the power lead back to the receiver. Push the power plug into the
            Pi's PWR port through the window, last. Push both leads' plugs into
            the hub through the receiver's right-hand window.""",
            Place(("@front",), _out(AHEAD)),
            Place(("power plug",), _out((0.0, 0.0, -60.0))),
            self.join("Pi power lead", "power plug", "iron"),
            Lay(("Pi signal lead", "Pi power lead")),
            self.join("Pi signal lead", "pi signal socket", "tweezers", (0, -1, 0)),
            self.join("Pi power lead", "pi power socket", "tweezers", (0, -1, 0)),
        )

    def rear(self) -> None:
        right = [n for n in self.s.parts if n.startswith("spacer-") and "right" in n]
        self.step(
            """Slide the right-hand spacers into the right rails from the rear,
            and push the rear cap into the rear port. They go in last: they
            close the way to the hub.""",
            *(
                Place((n,), _out(REAR))
                for n in sorted(right, key=lambda n: -self.s.parts[n].bounding_box()[0])
            ),
            Place(("rear-cap",), _out(REAR)),
        )

    def outside(self) -> None:
        cfg = self.cfg
        skins = [n for n in self.s.parts if n.startswith(("skin-", "accent-"))]
        muzzle = [n for n in skins if n.endswith("-muzzle")]
        if cfg.board == "esp32-cam":
            skins = [n for n in skins if n not in muzzle]
        bolts = [n[len("washer, ") :] for n in self.s.parts if n.startswith("washer, ")]
        # An accent lies under its cover.
        skins.sort(key=lambda n: (not n.startswith("accent-"), n))
        covers = [
            Place(
                (n,),
                _out(AHEAD if n in muzzle else LEFT if "-left" in n else RIGHT),
            )
            for n in skins
        ]
        driven = [a for b in bolts for a in self.bolt(b)]
        if self.covers:
            text = """Fit the covers from the sides, a lock nut in each hex
            pocket of the right-hand ones, and drive the through-bolts
            (M3 x 50, each on a washer) in from the left."""
        else:
            text = """With no covers, put a spacer collar on both ends of each
            through-bolt (M3 x 50, on a washer), drive the bolts in from the
            left, and hold each lock nut with a 5.5 mm wrench."""
        self.step(text, *covers, *driven)

    def drawer(self) -> None:
        cfg = self.cfg
        name = f"drawer-{cfg.power}"
        inside = {
            "aa": "the 4 x AA holder",
            "aaa": "the 4 x AAA holder",
            "18650": "the 18650 holder and the charger",
            "usb": "the cable, woven between its three posts",
        }[cfg.power]
        bench = [
            n
            for n in ("cell holder", "charger", "flat contact +", "flat contact -")
            if n in self.s.parts
        ]
        self.step(
            f"""Drawer. Fit {inside} and the two flat contacts, and solder
            {"them" if cfg.power != "usb" else "its 5 V and GND cores"} together.
            Put the O-ring and the thumbscrew in the drawer's foot, push the
            drawer into the grip and turn the thumbscrew in by hand.""",
            *self.bench(name, name, *bench, "thumbscrew", "thumbscrew O-ring"),
            Place((f"@{name}",), _out(OUT_OF_GRIP)),
        )

    def window(self) -> None:
        if self.cfg.board != "pi-zero-2w":
            return
        self.step(
            """Pi, 4. Push the HDMI and USB plugs into the Pi through the
            window as you need them, lay their cables over the clamp bar, and
            turn its thumbscrew in by hand.""",
            Place(("HDMI plug",), _out((0.0, 0.0, -60.0))),
            Place(("USB plug",), _out((0.0, 0.0, -60.0))),
            *self.bench("clamp", "cable-clamp", "clamp O-ring", "clamp thumbscrew"),
            Place(("@clamp",), _out((0.0, 0.0, -60.0))),
        )

    def all(self) -> Plan:
        self.step(
            """Print the fit coupon and set the clearance from it, then print
            the parts."""
        )
        self.trigger()
        self.hub()
        self.runs()
        if self.cfg.board == "esp32-cam":
            self.nose()
        self.grip()
        self.feedback()
        if self.cfg.board == "esp32-cam":
            self.front_esp32()
        else:
            self.front_pi()
        self.rear()
        self.outside()
        self.drawer()
        self.window()
        return Plan(self.s.name, tuple(self.steps))


def outline(a: Assembly) -> Plan:
    """The build plan with no solid meshed: for its text, and to compare
    plans. Parts slid in one after another may be in another order."""
    parts = {n: m3.Manifold.cube([1, 1, 1]) for n in a.printed}
    parts |= {b.label: m3.Manifold.cube([1, 1, 1]) for b in a.bought}
    leads = _leads(a.config, a, parts)
    if a.config.board == "pi-zero-2w":
        leads["camera ribbon"] = _ribbon(a.config, a)
    covers = any(n.startswith("skin-") for n in parts)
    s = Subject(f"modular {a.config.name}", parts, leads)
    return _Builder(a.config, s, covers).all()


def steps(a: Assembly) -> tuple[str, ...]:
    """The build steps' text."""
    return outline(a).texts()


# -- what a user does to the finished gun ----------------------------------------------


def charging_port() -> Vec:
    """The mouth of the 18650 drawer's USB-C port."""
    return tuple(
        G.grip_point(
            drawers.TP4056_S + TP4056[0] + 1.0,
            drawers.TP4056_A + TP4056[2] + drawers.TP4056_PORT[1] / 2,
            0,
        )
    )


def services(cfg: Config, s: Subject) -> tuple[Plan, ...]:
    out = []
    down = tuple(_v(G.GRIP_D, 1.0))
    if cfg.power != "usb":
        mine = tuple(
            n
            for n in (
                f"drawer-{cfg.power}",
                "cell holder",
                "charger",
                "flat contact +",
                "flat contact -",
                "thumbscrew",
                "thumbscrew O-ring",
            )
            if n in s.parts
        )
        out.append(
            Plan(
                "change the cells",
                (
                    Step(
                        "Undo the thumbscrew by hand and pull the drawer out.",
                        (Take(mine, _out(OUT_OF_GRIP)),),
                    ),
                ),
                finished=True,
            )
        )
    if cfg.power == "18650":
        port = charging_port()
        out.append(
            Plan(
                "charge the 18650",
                (
                    Step(
                        "Plug a USB-C charger into the port in the drawer's base.",
                        (
                            Touch(
                                "the charging port",
                                port,
                                "usb-c plug",
                                (down,),
                                ("charger",),
                            ),
                        ),
                    ),
                ),
                finished=True,
            )
        )
    if cfg.feedback in ("vibration", "solenoid"):
        lead = "board lead" if cfg.board == "esp32-cam" else "Pi signal lead"
        out.append(
            Plan(
                "bench check of the feedback device",
                (
                    Step(
                        f"Unplug the {lead} from the hub, then touch the carrier's "
                        "drive line to the hub's 5 V test pin.",
                        (Apply("DRIVE", "TEST 5V", (lead,)),),
                    ),
                ),
                finished=True,
            )
        )
    if cfg.board == "esp32-cam":
        out.append(_flash(s))
    else:
        out += [_window(), _sd_card(cfg, s)]
    pin = _middle(s.parts["5 V and GND test pins"], "-y")
    out.append(
        Plan(
            "test the supply",
            (
                Step(
                    "Touch a meter to the hub's 5 V and GND test pins.",
                    (
                        Touch(
                            "the test pins",
                            pin,
                            "probe",
                            SIDES,
                            ("5 V and GND test pins",),
                        ),
                    ),
                ),
            ),
            finished=True,
        )
    )
    return tuple(out)


def _flash(s: Subject) -> Plan:
    boot, socket = "BOOT button", "debug socket"
    up = (0.0, 0.0, 1.0)
    # A finger may lean in from the left, past the blaster ring's fin.
    return Plan(
        "flash the ESP32-CAM",
        (
            Step(
                "Hold the BOOT button on the nose's top while you switch the gun on.",
                (
                    Touch(
                        "the BOOT button",
                        _middle(s.parts[boot], "+z"),
                        "fingertip",
                        (up, (0.0, 0.4, 1.0)),
                        (boot,),
                    ),
                ),
            ),
            Step(
                "Plug a 3.3 V USB-serial adapter into the socket beside it.",
                (
                    Touch(
                        "the debug socket",
                        _middle(s.parts[socket], "+z"),
                        "serial adapter",
                        (up,),
                        (socket,),
                    ),
                ),
            ),
        ),
        finished=True,
    )


def _window() -> Plan:
    down = (0.0, 0.0, -60.0)
    return Plan(
        "plug in HDMI and USB",
        (
            Step(
                "Undo the clamp's thumbscrew by hand and take the clamp off.",
                (Take(("cable-clamp", "clamp O-ring", "clamp thumbscrew"), (down,)),),
            ),
            Step(
                "Pull the HDMI and USB plugs straight down, and push them back up.",
                (Take(("HDMI plug", "USB plug"), (down,)),),
            ),
        ),
        finished=True,
    )


def _sd_card(cfg: Config, s: Subject) -> Plan:
    """The last barrel comes off with all it holds; the card is at the rear
    end of the Pi. Told as the rest of the gun leaving the barrel."""
    dx = (cfg.barrels - 1) * G.BARREL_LEN
    x0 = dx - 0.5
    bolts = [n[len("washer, ") :] for n in s.parts if n.startswith("washer, ")]
    bolts = [n for n in bolts if _middle(s.parts[n])[0] < x0 + G.BARREL_LEN / 2]
    fixings = tuple(
        n for b in bolts for n in (b, f"washer, {b}", f"nut, {b}") if n in s.parts
    )
    rest = tuple(
        n
        for n, m in s.parts.items()
        if n not in fixings and m.bounding_box()[3] < x0 + 20.0
    )
    card = (G.PI_X0 + dx, G.PI_PCB_Y - 1.0, G.PI_Z0 + 15.0)
    return Plan(
        "take the Pi's micro-SD card out",
        (
            Step(
                "Undo the bolts at the last barrel's rear port and pull the barrel "
                "off with all it holds.",
                (Take(fixings), Take(rest, _out(REAR))),
            ),
            Step(
                "Pull the card out of the sled's rear end.",
                (
                    Touch(
                        "the micro-SD card",
                        card,
                        "tweezers",
                        ((-1.0, 0.0, 0.0),),
                        ("Pi Zero 2 W",),
                    ),
                ),
            ),
        ),
        finished=True,
    )


@lru_cache(maxsize=8)
def case(cfg: Config, covers: bool = True) -> Case:
    s = subject(cfg, covers)
    return Case(s, _Builder(cfg, s, covers).all(), services(cfg, s), nets.modular(cfg))


__all__ = ["case", "outline", "services", "steps", "subject"]

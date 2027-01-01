"""Both guns' electronics (see `buildability.netlist`): the one place that
says what each lead carries and what each part takes.

The leads' ways are what the wiring tables print. Voltages and currents are
worst cases; a value marked "estimate" should be measured on a real part.
"""

from __future__ import annotations

from boresight_case.buildability.netlist import (
    GND,
    Link,
    Load,
    Netlist,
    Pin,
    Pole,
    Regulator,
    Supply,
    Use,
)
from boresight_case.config import Config
from boresight_case.vendor import ESP32_HEADER, PI_SIGNAL_PINS, esp32_plug_pins

LOGIC = 3.6
ESP32_LOGIC = "datasheet: ESP32, inputs up to the 3.3 V supply + 0.3 V"
PI_LOGIC = "estimate: the Pi's GPIO are 3.3 V only, not 5 V tolerant; + 0.3 V"
ESP32_5V = (4.75, 5.5)
ESP32_LOAD = (
    0.5,
    "estimate: ESP32-CAM streaming, with Wi-Fi peaks; its flash LED off",
)
PI_LOAD = (0.8, "estimate: Pi Zero 2 W busy (0.6 A measured by others) and a camera")

CELLS = {
    # drawer: (what they are, volts nearly empty and fresh, source)
    "aa": ("4 AA cells", (4.0, 6.5), "estimate: NiMH at 1.0 V to new alkaline at 1.62"),
    "aaa": (
        "4 AAA cells",
        (4.0, 6.5),
        "estimate: NiMH at 1.0 V to new alkaline at 1.62",
    ),
    "18650": ("the 18650", (3.0, 4.25), "datasheet: Li-ion, 4.2 V charged, + 0.05"),
}

FEEDBACK_PINS = {
    "esp32-cam": {
        "vibration": ("5V", "GND", "IO12 (drive)", "nc"),
        "solenoid": ("cells, switched and fused", "GND", "IO12 (drive)", "nc"),
        "lra": ("3V3", "GND", "IO14 (SDA)", "IO15 (SCL)"),
    },
    "pi-zero-2w": {
        "vibration": ("5V", "GND", "GPIO22 (drive, pin 15)", "nc"),
        "solenoid": (
            "cells, switched and fused",
            "GND",
            "GPIO22 (drive, pin 15)",
            "nc",
        ),
        "lra": ("3V3 (pin 1)", "GND", "SDA (pin 3)", "SCL (pin 5)"),
    },
}
DEBUG_WAYS = (
    "BOOT",
    "GND",
    "nc (VCC is an output)",
    "socket RX",
    "socket TX",
    "nc (reset on some boards)",
)


def lead_ways(cfg: Config) -> dict[str, tuple[str, ...]]:
    """What each lead of a modular gun carries, way by way."""
    out = {
        "battery lead": ("+ (cells)", "- (cells)"),
        "trigger lead": ("switch", "GND"),
    }
    if cfg.feedback != "none":
        out["feedback lead"] = FEEDBACK_PINS[cfg.board][cfg.feedback]
    if cfg.buttons:
        out["buttons lead"] = (
            "GPIO4 (Start, pin 7)",
            "GPIO10 (Select, pin 19)",
            "GND",
        )
    if cfg.board == "esp32-cam":
        out["board lead"] = esp32_plug_pins("hub")
        out["debug lead"] = tuple(
            f"{p} -> {d}"
            for p, d in zip(esp32_plug_pins("debug"), DEBUG_WAYS, strict=True)
        )
    else:
        out["Pi signal lead"] = tuple(
            f"pin {n}: {s}" for n, s in PI_SIGNAL_PINS.items()
        )
        out["Pi power lead"] = ("5V", "GND")
    return out


def _power(cfg: Config) -> tuple[list[Supply], list[Link], list[Regulator]]:
    """From the drawer to the hub's 5 V."""
    links = [
        Link("the drawer's contacts", "DRAWER+", "CONTACT+"),
        Link("battery lead: +", "CONTACT+", "BAT"),
        Link(
            "power switch",
            "BAT",
            "SWITCHED",
            "switch",
            0.5,
            "listing: SS-12F44-G4, 0.5 A at 50 V (LCSC C698209)",
        ),
        Link(
            "ideal diode",
            "REG 5V",
            "HUB 5V",
            "diode",
            1.5,
            "datasheet: TI LM66100, 1.5 A continuous",
        ),
    ]
    if cfg.power == "usb":
        supplies = [
            Supply(
                "the USB tether",
                "DRAWER+",
                (4.75, 5.25),
                "datasheet: USB 2.0, 5 V +- 5%",
            )
        ]
    else:
        name, volts, source = CELLS[cfg.power]
        supplies = [Supply(name, "CELL+", volts, source, cells=True)]
        links.append(
            Link(
                "the charger's protection",
                "CELL+",
                "DRAWER+",
                "fuse",
                3.0,
                "listing: TP4056 module with DW01A and FS8205A, trips at about 3 A",
            )
            if cfg.power == "18650"
            else Link("the drawer's wires", "CELL+", "DRAWER+")
        )
    regulator = Regulator(
        "regulator",
        "SWITCHED",
        "REG 5V",
        (2.8, 22.0),
        5.15,
        1.5,
        "datasheet: Pololu S13V15F5, 2.8-22 V in, 5 V +- 3%, 1.5 A",
    )
    return supplies, links, [regulator]


def _feedback(cfg: Config) -> tuple[list[Link], list[Load]]:
    lead = "feedback lead"
    if cfg.feedback == "vibration":
        return [Link(f"{lead}: 5V", "HUB 5V", "MOTOR+")], [
            Load(
                "coin motor",
                "MOTOR+",
                0.1,
                (2.5, 3.6),
                "estimate: a 3 V, 10 mm coin motor; most list 3.3 to 3.6 V at most",
            )
        ]
    if cfg.feedback == "solenoid":
        return [
            Link(
                "solenoid fuse",
                "SWITCHED",
                "FUSED",
                "fuse",
                1.1,
                "listing: radial PTC, 1.1 A hold",
            ),
            Link(f"{lead}: cells", "FUSED", "SOLENOID+"),
        ], [
            Load(
                "solenoid",
                "SOLENOID+",
                1.1,
                (3.0, 6.5),
                "listing: Adafruit 2776, 5 V, 1.1 A; other makers' differ",
            )
        ]
    if cfg.feedback == "lra":
        return [Link(f"{lead}: 3V3", "HUB 3V3", "LRA 3V3")], [
            Load(
                "LRA driver",
                "LRA 3V3",
                0.1,
                (2.0, 5.2),
                "datasheet: TI DRV2605L, 2 to 5.2 V",
            )
        ]
    return [], []


def modular(cfg: Config) -> Netlist:
    """The modular gun's electronics in one configuration."""
    supplies, links, regulators = _power(cfg)
    more, loads = _feedback(cfg)
    links += more
    pins: list[Pin] = []
    drive = cfg.feedback in ("vibration", "solenoid")
    if cfg.board == "esp32-cam":
        lead = "board lead"
        links.append(Link(f"{lead}: 5V", "HUB 5V", "ESP32-CAM 5V"))
        for io in ("IO12", "IO13", "IO15", "IO14"):
            links.append(Link(f"{lead}: {io}", io, f"ESP32-CAM {io}"))
            pins.append(Pin(f"ESP32-CAM {io}", f"ESP32-CAM {io}", LOGIC, ESP32_LOGIC))
        loads.append(
            Load("ESP32-CAM", "ESP32-CAM 5V", ESP32_LOAD[0], ESP32_5V, ESP32_LOAD[1])
        )
        # modular-gun.md puts it on the debug board, "across 5V and GND"; the
        # debug lead is all that reaches that board.
        loads.append(
            Load(
                "capacitor", "DEBUG 5V", 0.0, (4.5, 10.0), "listing: 10 V electrolytic"
            )
        )
        drives, trigger = "IO12", "IO13"
    else:
        lead = "Pi signal lead"
        links.append(Link("Pi power lead: 5V", "HUB 5V", "PI 5V"))
        links.append(Link(f"{lead}: 3V3", "PI 3V3", "HUB 3V3"))
        regulators.append(
            Regulator(
                "the Pi's 3.3 V",
                "PI 5V",
                "PI 3V3",
                (4.5, 5.5),
                3.3,
                0.5,
                "estimate: the Pi's own converter, about 0.5 A to spare",
            )
        )
        for signal in PI_SIGNAL_PINS.values():
            if signal.startswith("GPIO") or signal in ("SDA", "SCL"):
                links.append(Link(f"{lead}: {signal}", signal, f"PI {signal}"))
                pins.append(Pin(f"Pi {signal}", f"PI {signal}", LOGIC, PI_LOGIC))
        loads.append(Load("Pi Zero 2 W", "PI 5V", PI_LOAD[0], (4.75, 5.5), PI_LOAD[1]))
        supplies.append(
            Supply(
                "the USB host", "PI 5V", (4.75, 5.25), "datasheet: USB 2.0, 5 V +- 5%"
            )
        )
        drives, trigger = "GPIO22", "GPIO17"
    if drive:
        links.append(Link("feedback lead: drive", drives, "DRIVE"))
    links.append(Link("trigger lead: switch", trigger, "TRIGGER"))
    links.append(Link("trigger switch", "TRIGGER", GND, "switch"))
    links.append(Link("5 V test pin", "HUB 5V", "TEST 5V"))

    own = [s.name for s in supplies if s.name != "the USB host"]
    on = frozenset({"power switch"})
    uses = [Use("switched on", frozenset(own), on)]
    if cfg.board == "pi-zero-2w":
        if cfg.power == "usb":
            uses.append(Use("on a USB host cable", frozenset({"the USB host"}), on))
        else:
            uses.append(
                Use(
                    "switched on, on a USB host cable",
                    frozenset({*own, "the USB host"}),
                    on,
                )
            )
    poles = [
        Pole("spring contact +", "CONTACT+"),
        Pole("spring contact -", GND),
        Pole("flat contact +", "DRAWER+"),
        Pole("flat contact -", GND),
    ]
    if cfg.power == "18650":
        poles += [
            Pole("charger B+ and OUT+", "CELL+"),
            Pole("charger B- and OUT-", GND),
        ]
    return Netlist(
        f"modular {cfg.name}",
        tuple(supplies),
        tuple(links),
        tuple(regulators),
        tuple(loads),
        tuple(pins),
        tuple(poles),
        tuple(uses),
        bare=("DRAWER+",),
        leads=lead_ways(cfg),
    )


# -- the hub's board -------------------------------------------------------------------

HUB_NETS = {
    "BAT": "Cells +",
    "SWITCHED": "Cells +, after the switch",
    "FUSED": "Cells +, after the switch and the fuse",
    "REG 5V": "The regulator's 5 V",
    "HUB 5V": "5 V",
    "HUB 3V3": "3.3 V, from the board",
}
WAYS = {
    "+": "BAT",
    "-": GND,
    "5V": "HUB 5V",
    "3V3": "HUB 3V3",
    "cells,": "FUSED",
}
LEFT_OPEN = "nc"


def hub(cfg: Config) -> tuple[tuple[str, str, str], ...]:
    """Every pin on the hub's board: (part, pin, net)."""
    esp32 = cfg.board == "esp32-cam"
    trigger = "IO13" if esp32 else "GPIO17"
    status = LEFT_OPEN if esp32 else "GPIO27"
    out = [
        ("power switch", "middle pin", "BAT"),
        ("power switch", "one outer pin", "SWITCHED"),
        ("power switch", "the other outer pin", LEFT_OPEN),
        ("regulator", "VIN", "SWITCHED"),
        ("regulator", "GND", GND),
        ("regulator", "VOUT", "REG 5V"),
        ("ideal diode", "IN", "REG 5V"),
        ("ideal diode", "GND", GND),
        ("ideal diode", "OUT", "HUB 5V"),
        ("power LED", "long leg, through its resistor", "HUB 5V"),
        ("power LED", "short leg", GND),
        ("status LED", "long leg, through its resistor", status),
        ("status LED", "short leg", LEFT_OPEN if esp32 else GND),
        ("solenoid fuse", "one leg", "SWITCHED"),
        ("solenoid fuse", "the other leg", "FUSED"),
        ("5 V and GND test pins", "5 V", "HUB 5V"),
        ("5 V and GND test pins", "GND", GND),
    ]
    ways = lead_ways(cfg)
    for lead, socket, count in HUB_SOCKETS:
        carried = ways.get(lead, (LEFT_OPEN,) * count)
        for n, way in enumerate(carried, 1):
            signal = way.split(": ")[-1].split(" ")[0]
            net = trigger if signal == "switch" else WAYS.get(signal, signal)
            out.append((socket, f"way {n}", net))
    return tuple(out)


HUB_SOCKETS = (
    # lead, socket, ways
    ("battery lead", "battery socket", 2),
    ("trigger lead", "trigger socket", 2),
    ("feedback lead", "feedback socket", 4),
    ("buttons lead", "buttons socket", 3),
    ("board lead", "esp32-cam socket", 6),
    ("Pi signal lead", "pi signal socket", 10),
    ("Pi power lead", "pi power socket", 2),
)


def hub_table(cfg: Config) -> list[str]:
    """What to join on the hub's board, a row for each net."""
    rows: dict[str, list[tuple[str, str]]] = {}
    for part, pin, net in hub(cfg):
        rows.setdefault(net, []).append((part, pin))
    loose = rows.pop(LEFT_OPEN, [])
    out = ["| Net | Join together |", "| --- | --- |"]
    for net, pins in rows.items():
        joined = "; ".join(f"{part}, {pin}" for part, pin in pins)
        if len(pins) == 1:
            joined += " (nothing else yet)"
        out.append(f"| {HUB_NETS.get(net, net)} | {joined} |")
    if loose:
        joined = "; ".join(f"{part}, {pin}" for part, pin in loose)
        out.append(f"| Leave open | {joined} |")
    return out


# -- the small gun ---------------------------------------------------------------------

SMALL_WAYS = {
    "trigger": ("IO13",),
    "button A": ("IO14",),
    "button B": ("IO15",),
    "GND 1": ("GND",),
    "GND 2": ("GND",),
    "GND 3": ("GND",),
    "cable 5V": ("5V",),
    "cable GND": ("GND",),
    "capacitor +": ("5V",),
    "capacitor -": ("GND",),
}


# What the small gun is powered from: the parts list asks for it.
SMALL_CHARGER = Supply(
    "the USB charger",
    "CHARGER 5V",
    (4.75, 5.25),
    "datasheet: USB 2.0, 5 V +- 5%",
    amps=1.0,
)
# The cable the parts list allows: 2 m, 24 AWG power cores, there and back.
SMALL_CABLE_OHMS = 4.0 * 0.0842
# Its board's regulator needs 1.3 V over what it gives, at the most
# (datasheet: AMS1117, 0.8 A), and the ESP32 works from 3.0 V.
SMALL_5V = (4.3, 5.5)


def small() -> Netlist:
    """The small gun: a cable, a board, a capacitor and three buttons, whose
    ground runs from the board through one button after another."""
    board = "ESP32-CAM GND"
    links = [
        Link(
            "cable 5V: 5V",
            "CHARGER 5V",
            "ESP32-CAM 5V",
            source="datasheet: 24 AWG copper, 0.0842 ohm a metre",
            ohms=SMALL_CABLE_OHMS,
        ),
        Link("cable GND: GND", GND, board),
        Link("GND 1: GND", board, "button A far side"),
        Link("GND 2: GND", "button A far side", "button B far side"),
        Link("GND 3: GND", "button B far side", "trigger far side"),
    ]
    pins = []
    for wire, (io,) in SMALL_WAYS.items():
        if io.startswith("IO"):
            assert io in ESP32_HEADER[+1]
            links.append(Link(f"{wire}: {io}", f"ESP32-CAM {io}", f"{wire} switch"))
            links.append(
                Link(f"{wire} switch", f"{wire} switch", f"{wire} far side", "switch")
            )
            pins.append(Pin(f"ESP32-CAM {io}", f"ESP32-CAM {io}", LOGIC, ESP32_LOGIC))
    charger = frozenset({SMALL_CHARGER.name})
    adapter = Supply(
        "the serial adapter",
        "ESP32-CAM 5V",
        (4.75, 5.25),
        "datasheet: USB 2.0, 5 V +- 5%",
        amps=0.5,
    )
    return Netlist(
        "small-esp32-cam",
        (SMALL_CHARGER, adapter),
        tuple(links),
        loads=(
            Load("ESP32-CAM", "ESP32-CAM 5V", ESP32_LOAD[0], SMALL_5V, ESP32_LOAD[1]),
            Load(
                "capacitor",
                "ESP32-CAM 5V",
                0.0,
                (4.3, 10.0),
                "listing: 10 V electrolytic",
            ),
        ),
        pins=tuple(pins),
        poles=(
            Pole("the cable's red core", "CHARGER 5V", said="step 4, measured"),
            Pole("the cable's black core", GND, said="step 4, measured"),
            Pole("the capacitor's long leg", "ESP32-CAM 5V", said="step 4"),
            Pole("the capacitor's striped side", GND, said="step 4"),
        ),
        uses=(
            Use("plugged in", charger),
            Use(
                "plugged in, every button held",
                charger,
                frozenset(
                    f"{w} switch" for w, (io,) in SMALL_WAYS.items() if io[:2] == "IO"
                ),
            ),
            # Before the cable is soldered on; never with it.
            Use("flashed through an adapter", frozenset({adapter.name})),
        ),
        returns=(
            ("the ESP32-CAM", board),
            *((f"the {p.net}", p.net) for p in pins),
        ),
        leads=dict(SMALL_WAYS),
    )

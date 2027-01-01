"""The case README and the two guns' guides agree with the code they describe."""

import itertools
import re
import tomllib
from pathlib import Path

from boresight_case import catalog
from boresight_case.config import (
    MECHANISMS,
    POWERS,
    TRIGGERS,
    VALID_POWERS,
    Config,
    shipped_configurations,
)
from boresight_case.interfaces import Fit
from boresight_case.parts.trigger import trigger_module

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
DOCS = {
    name: (ROOT / name).read_text()
    for name in ("README.md", "small-gun.md", "modular-gun.md")
}


def section(title: str) -> str:
    """The one section with this title, or the whole guide if it is its name."""
    found = [text for text in DOCS.values() if text.startswith(f"# {title}\n")]
    for text in DOCS.values():
        parts = re.split(r"^(?=## )", text, flags=re.M)
        found += [part for part in parts if part.startswith(f"## {title}\n")]
    assert len(found) == 1, (title, len(found))
    return found[0]


def test_every_module_part_named_in_the_guide_exists():
    names = {n for cfg in shipped_configurations() for n in catalog.part_names(cfg)}
    names |= {catalog.COLLAR}
    table = section("Modules").split("### Steel only")[0]
    for cell in re.findall(r"`([a-z0-9*-]+)`", table):
        pattern = re.compile("^" + cell.replace("*", ".+") + "$")
        assert any(pattern.match(n) for n in names), cell


def test_trigger_steps_name_its_purchased_parts():
    text = section("The trigger")
    for mechanism, trigger in itertools.product(MECHANISMS, TRIGGERS):
        for b in trigger_module(Fit(), mechanism, trigger).bought:
            if "nut" in b.label:
                continue
            assert b.label in text, b.label


def test_esp32_wiring_matches_the_firmware_defaults():
    kconfig = (REPO / "firmware/boresight-cam/main/Kconfig.projbuild").read_text()
    block = kconfig[kconfig.index("config BORESIGHT_TRIGGER_GPIO") :]
    default = re.search(r"default (\d+)", block).group(1)
    assert f"GPIO{default} and GND" in section("The board kits")


def test_pi_wiring_matches_the_gun_defaults():
    pins = tomllib.loads((REPO / "deploy/pi/boresight-gun.example.toml").read_text())[
        "pins"
    ]
    text = section("The board kits")
    assert f"GPIO{pins['trigger']} (pin 11)" in text
    assert f"GPIO{pins['led']} (pin 13)" in text


def test_drawer_table_matches_the_valid_configurations():
    table = section("Power")
    rows = dict(re.findall(r"^\| `([a-z0-9]+)` \| ([^|]+) \|", table, re.M))
    assert set(rows) == set(POWERS)
    for power, who in rows.items():
        assert ("Pi" in who) == (power in VALID_POWERS["pi-zero-2w"]), power
        assert "ESP32-CAM" in who


def test_skin_guide_names_every_zone_and_bolt():
    from boresight_case.export import interface_data

    guide = section("Skins")
    data = interface_data(Config(barrels=2))
    for z in data["keep_out_zones"]:
        assert f"`{z['name']}`" in guide, z["name"]
    for b in data["bolts"]:
        assert f"`{b['name']}`" in guide, b["name"]


def test_every_lead_in_the_wiring_table_is_in_the_guide():
    from boresight_case import wiring

    text = section("The hub and its leads")
    names = {
        lead.name
        for cfg in (
            Config(feedback="lra"),
            Config(board="pi-zero-2w", buttons=True, feedback="lra"),
        )
        for lead in wiring.leads(cfg)
    }
    for name in names:
        assert f"| {name} |" in text, name


def test_the_flashing_section_names_the_header_pins():
    from boresight_case.vendor import esp32_plug_pins

    kits = section("The board kits")
    assert ", ".join(esp32_plug_pins("debug")) in kits
    assert ", ".join(esp32_plug_pins("hub")) in section("The hub and its leads")
    assert "VCC is left unconnected" in kits
    assert "GND, nc, nc, RX (U0R), TX (U0T), nc" in kits


def test_style_table_matches_the_parameters():
    from boresight_case.styles import STYLE_PARAMS

    table = section("Skins")
    for style, params in STYLE_PARAMS.items():
        for p in params:
            assert f"| `{style}` | `{p.name}` |" in table, (style, p.name)
            if p.minimum is not None:
                assert f"{p.minimum:g} to {p.maximum:g}" in table, (style, p.name)


def test_documented_commands_parse():
    import shlex

    from boresight_case.cli import _parser

    commands = [
        line.strip()
        for text in DOCS.values()
        for line in text.splitlines()
        if line.strip().startswith("uv run boresight-case ")
    ]
    assert len(commands) >= 5
    for line in commands:
        args = shlex.split(line, comments=True)[3:]
        _parser().parse_args(args)


def test_the_other_documents_point_to_the_case():
    readme = (REPO / "README.md").read_text()
    for name in DOCS:
        assert f"](hardware/case/{name})" in readme or name == "modular-gun.md"
    assert "**must not be built yet**" in readme
    esp32 = (REPO / "docs/esp32-cam.md").read_text()
    assert "](../hardware/case/small-gun.md)" in esp32
    pi = (REPO / "deploy/pi/README.md").read_text()
    assert "](../../hardware/case/README.md)" in pi
    # The pins they quote are the modular gun's.
    case = section("The board kits")
    assert "| Trigger | GPIO13 and GND |" in esp32 and "GPIO13" in case
    for gpio, pin in (("17", "11"), ("27", "13")):
        assert f"**GPIO {gpio}**" in pi and f"pin {pin}" in pi
        assert f"GPIO{gpio} (pin {pin})" in case


# The scenarios of the specification that only a printed, assembled gun can
# confirm. Each must still exist in the specs and appear in the checklist.
HAND_CHECKED = (
    "Tuning before the full print",
    "Slicing with supports off",
    "Loading a part",
    "Shopping for an AA ESP32-CAM gun",
    "Wiring the LRA",
    "Printing without Python",
    "A drop onto a hard floor",
    "One bolt does three jobs",
    "Changing the drawer leaves the grip tight",
    "From standard to long",
    "A compact gun",
    "A bare bone",
    "Moving a carrier",
    "Taking the barrel off",
    "Nothing goes in upside down",
    "Bench test without skins",
    "A full teardown and rebuild",
    "Twenty rebuilds",
    "An hour of feedback",
    "Removing the trigger cassette",
    "Converting an ESP32-CAM gun to a Pi gun",
    "Flashing without unsoldering",
    "Reading the log",
    "Flashing in place",
    "Either camera module fits",
    "Swapping the SD card",
    "Plugging into a TV",
    "A tug on the cable",
    "A Pi on the 18650 drawer",
    "A Pi on a host cable",
    "Temperature after a long session",
    "No vignetting",
    "No software change",
    "Checking the solve state while aiming",
    "Starting a game",
    "Changing battery type",
    "A reversed drawer does not go in",
    "Swapping AA cells",
    "Testing the supply",
    "Taking one module out of the circuit",
    "Nearly flat NiMH cells",
    "The Pi at full load",
    "Switching off",
    "Charging overnight",
    "Running the cell down",
    "Pulling with the index finger",
    "Fitting an MX-style switch",
    "Changing to a microswitch",
    "A hard pull",
    "Release with a light microswitch",
    "A button instead of a lever",
    "Changing the vibration motor for the solenoid",
    "Fitting a carrier",
    "A kick while the Pi aims",
    "The LRA driver on the Pi's bus",
    "A vibration motor on a Pi on a host cable",
    "Power-up with today's software",
    "Bench check of a carrier",
    "Many kicks",
    "Changing style on an assembled gun",
    "A skin's screws line up",
    "Battery swap with skins on",
    "Plugging HDMI with covers on",
    "A two-colour gun",
    "Restyling keeps the zero",
    "Setup mode still opens",
    "Nothing rattles",
    "Full travel",
    "Building it in order",
    "A bad joint is found before the glue",
    "A pull on the cable",
)


def test_every_hand_checked_scenario_is_on_the_checklist():
    specs = REPO / "openspec"
    texts = "\n".join(
        p.read_text() for p in specs.rglob("spec.md") if "case-" in str(p.parent.name)
    )
    checklist = " ".join(
        (
            section("What only a printed gun can confirm")
            + section("What only a printed small gun can confirm")
        ).split()
    )
    for name in HAND_CHECKED:
        assert f"#### Scenario: {name}" in texts, name
        assert f"*{name}*" in checklist, name


def test_the_small_guns_guide_matches_its_build(tmp_path):
    """Every file the guide names is one `build-small` writes, and its
    pins are the ones the gun is wired to."""
    from boresight_case.config import Printer
    from boresight_case.small import layout as SL
    from boresight_case.small.assembly import NAME
    from boresight_case.small.output import build_small
    from boresight_case.vendor import ESP32_HEADER

    text = section("The small gun")
    out = build_small(Printer(), tmp_path / NAME)
    assert f"dist/{NAME}/" in text
    for name in re.findall(r"`([a-z0-9/_.-]+\.(?:stl|md|csv|svg))`", text):
        found = (out / name).is_file() or (out / "parts" / name).is_file()
        assert found, name
    pins = {ESP32_HEADER[r][p - 1] for r, p in SL.PINS.values()}
    for pin in pins - {"GND", "5V"}:
        assert pin in text, pin
    kconfig = (REPO / "firmware/boresight-cam/main/Kconfig.projbuild").read_text()
    block = kconfig[kconfig.index("config BORESIGHT_TRIGGER_GPIO") :]
    default = re.search(r"default (\d+)", block).group(1)
    assert f"IO{default} and GND" in text


def test_the_small_guns_steps_are_the_parts_lists():
    """The guide and bom.md give the same steps, notes and filament."""
    from boresight_case.buildability.plans.small import STEPS
    from boresight_case.small.output import COLOURS, NOTES

    # The parts list is plain text, so a link counts as its words.
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", section("The small gun"))
    text = " ".join(text.split())
    for n, step in enumerate(STEPS, 1):
        assert f"{n}. {step}" in text, step
    for words in (*NOTES, COLOURS):
        assert words in text, words


def test_the_small_guns_setup_hold_is_the_firmwares():
    from boresight_case.buildability.plans.small import STEPS

    setup = (REPO / "firmware/boresight-cam/main/setup.c").read_text()
    ms = int(re.search(r"#define HOLD_MS (\d+)u", setup).group(1))
    said = int(re.search(r"network appears, about (\d+) seconds", " ".join(STEPS))[1])
    # The firmware counts from when it has started, and then scans for
    # networks before it opens its own: someone who counts needs longer.
    assert ms / 1000 + 3 <= said <= ms / 1000 + 10


def test_the_modular_guns_steps_are_the_plans():
    """The guide gives the standard gun's steps, and the two that differ
    with the push button."""
    from boresight_case.assembly import build
    from boresight_case.buildability.plans.modular import steps

    text = section("Building the modular gun")
    std, button = text.split("With the push button")
    std, button = " ".join(std.split()), " ".join(button.split())
    ours = steps(build(Config(), with_skins=True))
    theirs = steps(build(Config(mechanism="button"), with_skins=True))
    end = 0
    for n, step in enumerate(ours, 1):
        end = std.index(f"{n}. {step}", end)
    assert f" {len(ours) + 1}. " not in std
    assert len(ours) == len(theirs)
    for n, (a, b) in enumerate(zip(ours, theirs, strict=True), 1):
        assert (f"{n}. {b}" in button) == (a != b), b


def test_the_readme_warns_while_faults_are_listed():
    """Which guns can be built today, and what can damage hardware."""
    from boresight_case.buildability import known

    text = " ".join(section("What can be built today").split())
    faulty = [k for k in known.known() if any(g.startswith("modular") for g in k.guns)]
    assert ("Do not print or wire the modular gun yet" in text) == bool(faulty)
    assert "The small gun can be built" in text
    assert not known.of_gun("small-esp32-cam")
    if any(k.danger for k in faulty):
        assert "can damage hardware" in text
        for words in ("5 V test pin", "USB host cable", "contact is positive"):
            assert words in text, words


def test_the_guide_of_a_faulty_gun_opens_with_the_warning():
    from boresight_case.buildability import known

    opening = {name: text.split("\n## ")[0] for name, text in DOCS.items()}
    faulty = any(g.startswith("modular") for k in known.known() for g in k.guns)
    warned = opening["modular-gun.md"].split("\n\n")[1]
    assert ("**Do not print or wire this gun yet" in warned) == faulty
    assert ("README.md#what-can-be-built-today" in warned) == faulty
    assert "Do not print" not in opening["small-gun.md"]


def test_the_guides_give_no_pin_setting_the_software_refuses():
    source = (REPO / "src/boresight/gun/config.py").read_text()
    block = source[source.index("class PinsConfig") :].split("@dataclass")[0]
    keys = set(re.findall(r"^    (\w+):", block, re.M))
    assert {"trigger", "led"} <= keys
    for key in re.findall(r"`\[pins\] (\w+)", "\n".join(DOCS.values())):
        assert key in keys, key


def test_the_review_checklist_covers_what_no_check_does():
    from boresight_case.buildability import registry

    registry.load()
    text = (ROOT / "REVIEW.md").read_text()
    for name in registry.CHECKS:
        assert f"`{name}`" in text, name
    design = REPO / "openspec"
    assert any(design.rglob("*add-case-buildability-checks/design.md"))
    skill = REPO / ".claude/skills/review-case-build/SKILL.md"
    assert "disable-model-invocation: true" in skill.read_text()
    assert "hardware/case/REVIEW.md" in skill.read_text()

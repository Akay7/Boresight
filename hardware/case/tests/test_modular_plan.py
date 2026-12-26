"""The modular gun's build plan. The gun has faults, all of them listed: a
new one fails here, and so does one on the list that is gone."""

from __future__ import annotations

from dataclasses import replace
from functools import cache

import pytest
from conftest import assembly

from boresight_case import bom, nets, wiring
from boresight_case.buildability import known, registry, report
from boresight_case.buildability.netlist import GND
from boresight_case.buildability.plan import GUN, Apply, Place, Plan, Step, moving, walk
from boresight_case.buildability.plans import modular
from boresight_case.config import Config, shipped_configurations
from boresight_case.parts import carriers

registry.load()
PI = "pi-zero-2w"
# One gun for each distinct step, as the first test below makes sure.
GUNS = (
    Config(),
    Config(barrels=2),
    Config(style="blaster"),
    Config(
        power="aaa",
        feedback="vibration",
        barrels=2,
        style="blaster",
        trigger="microswitch",
    ),
    Config(
        power="usb",
        feedback="lra",
        barrels=0,
        mechanism="button",
        trigger="microswitch",
    ),
    Config(board=PI, power="aa"),
    Config(board=PI, power="18650", feedback="solenoid", buttons=True, style="blaster"),
    Config(board=PI, power="usb", barrels=2, mechanism="button", camera="cm2"),
)
BARE = Config(power="usb")  # built without covers


@cache
def reports() -> tuple[report.Report, ...]:
    configs = (*GUNS, BARE)
    return tuple(report.many(configs, [c in GUNS for c in configs]))


def test_the_guns_checked_have_every_step_of_every_shipped_gun():
    have = {s for c in GUNS for s in modular.outline(assembly(c, True)).steps}
    for cfg in shipped_configurations():
        left = set(modular.outline(assembly(cfg, True)).steps) - have
        assert not left, (cfg.name, [s.text for s in left])


def test_no_gun_has_a_fault_that_is_not_listed():
    assert [f.text() for r in reports() for f in r.new] == []


def test_every_listed_fault_still_occurs():
    met = {k for r in reports() for k, _ in r.known}
    assert [(k.id, k.check, k.parts) for k in known.known() if k not in met] == []


def test_no_gun_is_blamed_for_a_fault_it_does_not_have():
    """What `build` and the parts lists print comes from the list alone."""
    for r in reports():
        if r.gun.endswith(" bench"):
            continue  # not a gun anyone builds from a parts list
        said = {f[0] for f in known.of_gun(r.gun)}
        assert said == {k.id for k, _ in r.known}, r.gun


def test_the_hub_slid_in_whole_is_caught():
    """The way the README used to say: every part of it hits the wall."""
    case = modular.case(Config())
    steps = []
    for s in case.build.steps:
        acts = [a for a in s.actions if not (isinstance(a, Place) and _hub(a))]
        if len(acts) != len(s.actions):
            whole = Place(("@hub plate", "@hub board"), ((-130.0, 0.0, 0.0),))
            acts.insert(3 if len(acts) > 3 else len(acts), whole)
        steps.append(Step(s.text, tuple(acts)))
    found = registry.CHECKS["motion"].run(
        case.broken(build=Plan(case.build.name, tuple(steps)), service=())
    )
    hit = {f.parts[0]: f.detail for f in found if f.parts[1] == "receiver"}
    assert {"power switch", "power LED", "status LED"} <= set(hit)
    assert "mm from home" in hit["power switch"]


def _hub(a: Place) -> bool:
    return bool({"@hub plate", "@hub board"} & set(a.what))


@pytest.mark.parametrize("board", ("esp32-cam", PI))
def test_five_volts_on_a_drive_line_with_the_board_plugged_in_is_caught(board):
    case = modular.case(Config(board=board, power="usb", feedback="vibration"))
    check = registry.CHECKS["over-voltage"]
    pin = nets.FEEDBACK_PINS[board]["vibration"][2].split(" ")[0]
    assert not any(pin in f.parts[0] for f in check.run(case))
    plugged = tuple(
        Plan(
            p.name,
            tuple(
                Step(
                    s.text,
                    tuple(
                        replace(a, unplugged=()) if isinstance(a, Apply) else a
                        for a in s.actions
                    ),
                )
                for s in p.steps
            ),
            p.finished,
        )
        for p in case.service
    )
    found = check.run(case.broken(service=plugged))
    assert any(pin in f.parts[0] for f in found), [f.text() for f in found]


def test_a_socket_takes_no_room_for_a_plug_that_is_not_in_it():
    """The parts are drawn with their plugs on."""
    case = modular.case(Config())
    unused = "pi signal socket"
    *_, (_, _, state) = walk(case.build, case.subject)
    assert state.plugged("esp32-cam socket", case.subject.leads)
    assert not state.plugged(unused, case.subject.leads)
    assert (
        case.subject.bare[unused].volume() < case.subject.parts[unused].volume() - 100
    )


def test_a_bench_group_moves_as_one():
    case = modular.case(Config())
    for _, a, state in walk(case.build, case.subject):
        if isinstance(a, Place) and a.into == GUN and "@grip" in a.what:
            assert {"grip", "trigger-blade", "trigger switch"} <= set(moving(a, state))
            return
    raise AssertionError("the grip is never fitted")


# -- the parts list --------------------------------------------------------------------


@pytest.mark.parametrize("cfg", GUNS, ids=lambda c: c.name)
def test_every_pin_on_the_hub_is_joined_once(cfg):
    pins = nets.hub(cfg)
    assert len({(part, pin) for part, pin, _ in pins}) == len(pins)
    skip = ("hub perfboard", "hub screw", "nut,")
    bought = {b.label for b in carriers.hub_parts()}
    assert {p for p, _, _ in pins} == {b for b in bought if not b.startswith(skip)}
    for s in carriers.SOCKETS:
        assert sum(p == f"{s.lead} socket" for p, _, _ in pins) == s.ways, s.lead
    text = "\n".join(nets.hub_table(cfg))
    for part, pin, _ in pins:
        # Ended by what follows it: "way 1" is not "way 10".
        ends = (";", " |", " (nothing")
        assert sum(text.count(f"{part}, {pin}{e}") for e in ends) == 1, (part, pin)


@pytest.mark.parametrize("cfg", GUNS, ids=lambda c: c.name)
def test_the_hubs_nets_are_the_netlists(cfg):
    """Each way of each lead ends on the net the netlist starts it from."""
    by_lead: dict[str, set[str]] = {}
    for part, _, net in nets.hub(cfg):
        by_lead.setdefault(part, set()).add(net)
    socket = {lead: s for lead, s, _ in nets.HUB_SOCKETS}
    checked = 0
    for link in nets.modular(cfg).links:
        lead = link.name.split(": ")[0]
        if ": " not in link.name or lead not in socket:
            continue
        assert {link.a, link.b} & by_lead[socket[lead]], link.name
        checked += 1
    assert checked >= 5
    assert GND in by_lead["battery socket"]
    names = {lead.name for lead in wiring.leads(cfg)} - {"debug lead"}
    assert names <= set(socket)


@pytest.mark.parametrize("cfg", GUNS[::3], ids=lambda c: c.name)
def test_a_parts_list_opens_with_the_guns_faults_and_gives_its_steps(cfg):
    a = assembly(cfg, True)
    text = bom.markdown(a)
    faults = known.of_gun(f"modular {cfg.name}")
    head = text.split("\n## ")[0]
    assert faults and head.index("Do not build this gun yet") < head.index("Board ")
    for _, what, danger in faults:
        assert f"{'**Can damage hardware.** ' if danger else ''}{what}" in head
    for n, step in enumerate(modular.steps(a), 1):
        assert f"\n{n}. {step}\n" in text
    assert modular.case(cfg).build.texts() == modular.steps(a)


def test_a_parts_list_without_faults_has_no_warning():
    assert bom.warning([]) == []

"""The electronics as data: nets, what joins them, what feeds and loads
them, and each part's limits.

Worst-case DC only. For each way a gun can be used (`Use`), every net gets
the highest and the lowest voltage that can reach it, and every part the
current drawn through it. It is not a circuit simulator: it knows no timing and no
resistor values beyond "this one limits the current".

Every limit names its source: a "datasheet", a distributor's "listing", or
an "estimate" that should be measured.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field, replace

from boresight_case.buildability.plan import Apply, Finding
from boresight_case.buildability.registry import Case, check

GND = "GND"


@dataclass(frozen=True)
class Supply:
    name: str
    net: str
    volts: tuple[float, float]  # empty or loaded, and full
    source: str
    cells: bool = False  # it must be fused, and never fed
    amps: float = math.inf  # the most it gives


@dataclass(frozen=True)
class Link:
    """Two nets joined. A "diode" conducts from `a` to `b` only."""

    name: str
    a: str
    b: str
    kind: str = "wire"  # wire, switch, fuse, diode, resistor
    amps: float = math.inf  # its rating
    source: str = ""
    ohms: float = 0.0  # there and back, for a cable long enough to matter


@dataclass(frozen=True)
class Regulator:
    name: str
    a: str
    b: str
    takes: tuple[float, float]
    gives: float
    amps: float
    source: str
    efficiency: float = 0.85


@dataclass(frozen=True)
class Load:
    name: str
    net: str
    amps: float
    volts: tuple[float, float]  # what it works on
    source: str


@dataclass(frozen=True)
class Pin:
    """An input or output that takes no more than `volts`."""

    name: str
    net: str
    volts: float
    source: str


@dataclass(frozen=True)
class Pole:
    """A battery contact or terminal: which way round it goes must be said
    on the part or in the instructions (`said`: where)."""

    name: str
    net: str
    said: str = ""


@dataclass(frozen=True)
class Use:
    """One way a gun is used: what is connected, and which switches are
    closed."""

    name: str
    supplies: frozenset[str]
    closed: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Netlist:
    name: str
    supplies: tuple[Supply, ...]
    links: tuple[Link, ...] = ()
    regulators: tuple[Regulator, ...] = ()
    loads: tuple[Load, ...] = ()
    pins: tuple[Pin, ...] = ()
    poles: tuple[Pole, ...] = ()
    uses: tuple[Use, ...] = ()
    # Nets bare where metal can touch them, with what can bridge them.
    bare: tuple[str, ...] = ()
    # (what, net): each needs a way back to ground with every switch closed.
    returns: tuple[tuple[str, str], ...] = ()
    # What each lead carries, way by way, as its table says it.
    leads: dict[str, tuple[str, ...]] = field(default_factory=dict)

    def changed(self, **fields) -> Netlist:
        return replace(self, **fields)

    def limits(self) -> Iterator[tuple[str, str]]:
        """(part, source) for everything with a limit."""
        for part in (*self.supplies, *self.regulators, *self.loads, *self.pins):
            yield part.name, part.source
        for link in self.links:
            if link.amps < math.inf or link.ohms:
                yield link.name, link.source


# -- what reaches what -----------------------------------------------------------------


@dataclass(frozen=True)
class _Live:
    """A netlist in one use."""

    n: Netlist
    use: Use

    def supplies(self) -> list[Supply]:
        return [s for s in self.n.supplies if s.name in self.use.supplies]

    def links(self) -> list[Link]:
        return [
            k for k in self.n.links if k.kind != "switch" or k.name in self.use.closed
        ]


def reached(
    live: _Live,
    supplies: Iterable[Supply],
    without: str = "",
    high: bool = True,
) -> dict[str, float]:
    """The voltage that reaches each net from `supplies`: the highest, or
    with `high` false the lowest a supply gives. `without` leaves one link
    or regulator out."""
    pick: Callable = max
    volts: dict[str, float] = {}
    for s in supplies:
        v = s.volts[1] if high else s.volts[0]
        volts[s.net] = pick(volts.get(s.net, 0.0), v)
    links = [k for k in live.links() if k.name != without]
    regs = [r for r in live.n.regulators if r.name != without]
    for _ in range(len(links) + len(regs) + 1):
        before = dict(volts)
        for k in links:
            pairs = ((k.a, k.b),) if k.kind == "diode" else ((k.a, k.b), (k.b, k.a))
            for a, b in pairs:
                if a in volts and GND not in (a, b):
                    volts[b] = pick(volts.get(b, 0.0), volts[a])
        for r in regs:
            if volts.get(r.a, 0.0) >= r.takes[0]:
                volts[r.b] = pick(volts.get(r.b, 0.0), r.gives)
        if volts == before:
            break
    return volts


def drawn(live: _Live, part: Link | Regulator) -> float:
    """The most current through a part: what the loads that only it feeds
    draw, a regulator's share at its lowest input."""
    all_on = reached(live, live.supplies(), high=False)
    left = reached(live, live.supplies(), without=part.name, high=False)
    behind = {net for net in all_on if net not in left}
    amps = 0.0
    for load in live.n.loads:
        if load.net not in behind:
            continue
        need = load.amps
        for r in live.n.regulators:
            # Through this regulator, and the part is on its input side.
            fed = reached(live, live.supplies(), without=r.name, high=False)
            if r.name != part.name and load.net not in fed and r.a in behind | {part.a}:
                need = load.amps * r.gives / (r.efficiency * all_on[r.a])
        amps += need
    return amps


# -- the checks ------------------------------------------------------------------------


def _uses(case: Case) -> Iterator[tuple[_Live, str, int]]:
    """Every use, and every bench test the plans ask for, as (netlist in
    that use, what it is, step)."""
    n = case.netlist
    for use in n.uses:
        yield _Live(n, use), use.name, 0
    for plan in case.plans:
        for step, action in plan.actions():
            if not isinstance(action, Apply):
                continue
            joined = Link("the bench test's touch", action.source, action.net)
            out = tuple(k for k in n.links if _unplugged(k, action))
            links = tuple(k for k in n.links if k not in out)
            tested = n.changed(links=(*links, joined))
            for use in n.uses:
                yield _Live(tested, use), f"{plan.name}, step {step}, {use.name}", step


def _unplugged(link: Link, action: Apply) -> bool:
    """A lead's ways are links named "<lead>: <way>"."""
    return link.name.split(":")[0] in action.unplugged


def _once(found: list[Finding]) -> list[Finding]:
    """One finding for each part, not one for each use it fails in."""
    seen: dict[tuple, Finding] = {}
    for f in found:
        seen.setdefault((f.check, f.parts), f)
    return list(seen.values())


@check("over-voltage")
def over_voltage(case: Case) -> list[Finding]:
    """No pin, load or regulator sees more than it takes."""
    if case.netlist is None:
        return []
    out = []
    for live, what, _ in _uses(case):
        volts = reached(live, live.supplies())
        limits = [(p.name, p.net, p.volts) for p in live.n.pins]
        limits += [(p.name, p.net, p.volts[1]) for p in live.n.loads]
        limits += [(r.name, r.a, r.takes[1]) for r in live.n.regulators]
        for name, net, most in limits:
            if volts.get(net, 0.0) > most + 0.01:
                detail = f"gets {volts[net]:.1f} V, takes {most:.1f}: {what}"
                out.append(Finding("over-voltage", (name,), detail))
    return _once(out)


@check("back-feed")
def back_feed(case: Case) -> list[Finding]:
    """No supply is fed by another."""
    if case.netlist is None:
        return []
    out = []
    for live, what, _ in _uses(case):
        for s in live.supplies():
            others = [o for o in live.supplies() if o.name != s.name]
            if s.net in reached(live, others):
                feeding = ", ".join(
                    o.name for o in others if s.net in reached(live, [o])
                )
                out.append(
                    Finding("back-feed", (s.name,), f"is fed by {feeding}: {what}")
                )
    return _once(out)


@check("short")
def short(case: Case) -> list[Finding]:
    """No supply is joined straight to ground."""
    if case.netlist is None:
        return []
    out = []
    for live, what, _ in _uses(case):
        joined = {s.net: s.name for s in live.supplies()}
        links = [k for k in live.links() if k.kind != "resistor"]
        for _ in links:
            for k in links:
                pairs = ((k.a, k.b),) if k.kind == "diode" else ((k.a, k.b), (k.b, k.a))
                for a, b in pairs:
                    if a in joined and a != GND:
                        joined.setdefault(b, joined[a])
        if GND in joined:
            out.append(Finding("short", (joined[GND],), f"is joined to ground: {what}"))
    return _once(out)


@check("overload")
def overload(case: Case) -> list[Finding]:
    """No part carries more than its rating."""
    if case.netlist is None:
        return []
    out = []
    for live, what, _ in _uses(case):
        for s in live.supplies():
            # As if it fed the gun through a link of its own.
            behind = replace(s, net=f"{s.name}, inside")
            outlet = Link(f"{s.name}, outlet", behind.net, s.net)
            n = live.n.changed(
                supplies=tuple(behind if o is s else o for o in live.n.supplies),
                links=(*live.n.links, outlet),
            )
            amps = drawn(replace(live, n=n), outlet)
            if amps > s.amps + 0.005:
                detail = f"has to give {amps:.1f} A, rated {s.amps:g}: {what}"
                out.append(Finding("overload", (s.name,), detail))
        rated = [k for k in live.links() if k.amps < math.inf]
        for part in (*rated, *live.n.regulators):
            amps = drawn(live, part)
            if amps > part.amps + 0.005:
                detail = f"carries {amps:.1f} A, rated {part.amps:g}: {what}"
                out.append(Finding("overload", (part.name,), detail))
    return _once(out)


def _lowest(live: _Live, load: Load) -> float:
    """The lowest voltage a load gets in one use: 0 if none reaches it."""
    volts = reached(live, live.supplies(), high=False).get(load.net, 0.0)
    for k in live.links():
        if k.ohms and load.net not in reached(live, live.supplies(), without=k.name):
            volts -= drawn(live, k) * k.ohms
    return volts


@check("unsupplied")
def unsupplied(case: Case) -> list[Finding]:
    """Everything that needs a supply gets one in some use, and enough in
    each use that brings it one: with the supply at its lowest, and what
    its cable loses taken off."""
    if case.netlist is None:
        return []
    out = []
    for load in case.netlist.loads:
        got = [
            (_lowest(live, load), use.name)
            for use in case.netlist.uses
            if load.net in reached(live := _Live(case.netlist, use), live.supplies())
        ]
        if not got:
            detail = f"needs {load.volts[0]:g} V and gets none in any use"
            out.append(Finding("unsupplied", (load.name,), detail))
            continue
        worst, what = min(got)
        if worst < load.volts[0] - 0.005:
            detail = (
                f"needs {load.volts[0]:g} V and gets {worst:.2f} with its supply at "
                f"its lowest: {what}"
            )
            out.append(Finding("unsupplied", (load.name,), detail))
    return out


@check("fuse")
def fuse(case: Case) -> list[Finding]:
    """Cells reach nothing bare, and no switch or regulator, unless a fuse
    is in the way."""
    if case.netlist is None:
        return []
    out = []
    n = case.netlist
    for s in n.supplies:
        if not s.cells:
            continue
        everything = _Live(n, Use("", frozenset({s.name}), frozenset()))
        unfused = replace(
            everything, n=n.changed(links=tuple(k for k in n.links if k.kind != "fuse"))
        )
        live = reached(unfused, [s])
        open_to = [b for b in n.bare if b in live]
        if open_to:
            detail = f"reach {', '.join(open_to)}, bare, with no fuse in the way"
            out.append(Finding("fuse", (s.name,), detail))
    return out


@check("polarity")
def polarity(case: Case) -> list[Finding]:
    """Which way round each battery contact goes is said somewhere."""
    if case.netlist is None:
        return []
    return [
        Finding("polarity", (p.name,), "nothing says which pole it is")
        for p in case.netlist.poles
        if not p.said
    ]


@check("ways")
def ways(case: Case) -> list[Finding]:
    """Each lead carries, way by way, what the netlist says, and the gun has
    every lead the netlist has."""
    if case.netlist is None:
        return []
    out = [
        Finding("ways", (name,), "is in the netlist and not in the gun")
        for name in case.netlist.leads
        if name not in case.subject.leads
    ]
    for name, lead in case.subject.leads.items():
        if lead.flat:
            continue  # bought whole, with both its ends
        said = case.netlist.leads.get(name)
        if said is None:
            out.append(Finding("ways", (name,), "is not in the netlist"))
        elif lead.ways != said:
            wrong = [
                f"{a or 'nothing'} instead of {b or 'nothing'}"
                for a, b in itertools.zip_longest(lead.ways, said)
                if a != b
            ]
            out.append(Finding("ways", (name,), f"carries {'; '.join(wrong)}"))
    return out


@check("returns")
def returns(case: Case) -> list[Finding]:
    """Everything has a way back to ground: a switch or a board whose
    ground wire is missing does nothing."""
    if case.netlist is None:
        return []
    links = [k for k in case.netlist.links if k.kind != "diode"]
    joined = {GND}
    for _ in links:
        joined |= {n for k in links for n in (k.a, k.b) if {k.a, k.b} & joined}
    return [
        Finding("returns", (what,), f"has no way back to ground from {net}")
        for what, net in case.netlist.returns
        if net not in joined
    ]


@check("limits")
def limits(case: Case) -> list[Finding]:
    """Every limit says where it comes from."""
    if case.netlist is None:
        return []
    kinds = ("datasheet:", "listing:", "estimate:")
    return [
        Finding("limits", (name,), "its limit names no source")
        for name, source in case.netlist.limits()
        if not source.startswith(kinds)
    ]


def table(n: Netlist) -> list[str]:
    """The connections, one row for each net, for the parts list."""
    rows: dict[str, list[str]] = {}
    for s in n.supplies:
        rows.setdefault(s.net, []).append(f"{s.name} +")
    for k in n.links:
        rows.setdefault(k.a, []).append(f"{k.name} in" if k.kind == "diode" else k.name)
        rows.setdefault(k.b, []).append(
            f"{k.name} out" if k.kind == "diode" else k.name
        )
    for r in n.regulators:
        rows.setdefault(r.a, []).append(f"{r.name} in")
        rows.setdefault(r.b, []).append(f"{r.name} out")
    for part in (*n.loads, *n.pins):
        rows.setdefault(part.net, []).append(part.name)
    out = ["| Net | Joined to it |", "| --- | --- |"]
    return out + [
        f"| {net} | {'; '.join(dict.fromkeys(p))} |" for net, p in rows.items()
    ]

"""A build plan: the steps a builder follows, and what each one does to
the model, so that the instructions and the checks are one list.

A plan is written in the gun's coordinates. Parts are named as in the
assembly: printed parts by name, bought parts by label. `GUN` is the gun
being built; any other group is something put together on the bench and
placed as one.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field, replace

import manifold3d as m3

Vec = tuple[float, float, float]
GUN = "gun"


@dataclass(frozen=True)
class Contact:
    """Two parts that may overlap, why, and by how much at most (mm^3)."""

    a: str
    b: str
    why: str  # "press fit", "clip", "thread"
    limit: float

    def holds(self, x: str, y: str) -> bool:
        return {x, y} == {self.a, self.b}


@dataclass(frozen=True)
class Place:
    """Parts, or a whole bench group, brought to their place.

    `out` is the way out from home, as displacements one after another:
    the part comes in along it backwards. Nothing for the first part of a
    group, or for one placed on an open bench.
    """

    what: tuple[str, ...]
    out: tuple[Vec, ...] = ()
    into: str = GUN
    # Clips that give on the way in, then hold: the part moves without
    # them (`Subject.bare`), and with them it may not come back out.
    clips: bool = False


@dataclass(frozen=True)
class Loose:
    """A part put into the gun but held away from home by `at`, for another
    to go in first; a `Place` then takes it home."""

    part: str
    at: Vec
    out: tuple[Vec, ...] = ()
    into: str = GUN


@dataclass(frozen=True)
class Take:
    """Parts taken out of the gun, along `out`."""

    what: tuple[str, ...]
    out: tuple[Vec, ...] = ()  # none: one by one, any way they like


@dataclass(frozen=True)
class Unjoin:
    """A lead's end pulled off by hand."""

    lead: str
    end: int


@dataclass(frozen=True)
class Lay:
    """Leads laid into the gun from an open side, or, with no `out`, led by
    hand through open space."""

    leads: tuple[str, ...]
    out: tuple[Vec, ...] = ()
    into: str = GUN


@dataclass(frozen=True)
class Join:
    """One end of a lead connected: `tool` is what does it (see `reach`),
    and `ways` the directions it may come from, outward from the joint."""

    lead: str
    end: int  # 0 or 1
    tool: str
    ways: tuple[Vec, ...] = ()  # none: on the open bench


@dataclass(frozen=True)
class Offer:
    """A group held away from home while its leads are joined."""

    group: str
    by: Vec


@dataclass(frozen=True)
class Drive:
    """A screw put in from outside, with its tool and what holds its nut."""

    screw: str
    also: tuple[str, ...]  # its washer and nut
    tool: str
    way: Vec  # outward from its head
    nut_tool: str = ""  # nothing if the nut sits in a pocket
    nut_way: Vec = (0.0, 0.0, 0.0)


@dataclass(frozen=True)
class Fill:
    """Glue: in a well or on a face. What it needs is checked by the gun's
    own checks; the plan says when it goes in."""

    what: str


@dataclass(frozen=True)
class Touch:
    """A tool or a plug brought to a point of the gun: a probe to a pin, a
    charger to its port."""

    what: str  # named in the report
    at: Vec
    tool: str
    ways: tuple[Vec, ...]
    on: tuple[str, ...] = ()  # the parts it is meant to touch


@dataclass(frozen=True)
class Apply:
    """A bench test's electrical act: `net` joined to `source`'s net."""

    net: str
    source: str
    unplugged: tuple[str, ...] = ()  # leads the step says to unplug first


Action = (
    Place | Loose | Take | Unjoin | Lay | Join | Offer | Drive | Fill | Touch | Apply
)


@dataclass(frozen=True)
class Step:
    text: str
    actions: tuple[Action, ...] = ()


@dataclass(frozen=True)
class Plan:
    name: str
    steps: tuple[Step, ...]
    # A service plan starts from the finished gun.
    finished: bool = False

    def texts(self) -> tuple[str, ...]:
        return tuple(s.text for s in self.steps)

    def actions(self) -> Iterator[tuple[int, Action]]:
        for n, step in enumerate(self.steps, 1):
            for a in step.actions:
                yield n, a


@dataclass(frozen=True)
class Lead:
    """A wire or a cable, as the plan's checks see it."""

    parts: tuple[str, str]  # what each end is joined to
    ends: tuple[Vec, Vec]  # where, at home
    length: float  # as cut
    wires: int = 1
    diameter: float = 1.6
    # The box each end is before it is joined: a bare wire, or a plug.
    plug: tuple[Vec, Vec] = ((1.6, 1.6, 6.0), (1.6, 1.6, 6.0))
    flat: bool = False  # a ribbon: it turns its plane only at a fold
    ways: tuple[str, ...] = ()  # what each way carries, as its table says
    # Where its extra length goes in the finished gun: x0, x1, y0, ...
    stow: tuple[float, ...] = ()
    # The length of its way through the finished gun; 0 if it has none set.
    path: float = 0.0


@dataclass(frozen=True)
class Passage:
    """A way wires take together: a ball as wide as their bundle must pass
    along it."""

    name: str
    path: tuple[Vec, ...]
    wires: int
    diameter: float
    through: tuple[str, ...]  # the parts that bound it


@dataclass(frozen=True)
class Held:
    """Something the finished gun must hold: moved by `by`, it must press
    into what is round it."""

    name: str
    part: str  # a part's name, or anything else if `mesh` is given
    by: tuple[Vec, ...]
    mesh: m3.Manifold | None = None


@dataclass(frozen=True)
class Pad:
    """A pin that is soldered to a board: where it is, and which board."""

    part: str
    at: Vec
    board: str


@dataclass(frozen=True)
class Terminal:
    """A pin that leads are joined to: where it is, on which part, and the
    net printed beside it ("" for a switch's, which has none)."""

    part: str
    name: str
    at: Vec
    net: str = ""


@dataclass(frozen=True)
class Glue:
    """What a `Fill` needs: the parts that must be in the gun before it,
    and whether anything may come after it."""

    after: tuple[str, ...]
    last: bool = False


@dataclass(frozen=True)
class Use:
    """Something the finished gun must have room for, as a space that grows
    with one size (see `use`)."""

    name: str
    space: Callable[[float], m3.Manifold]
    needs: float
    most: float  # as far as it is worth measuring
    unit: str
    on: tuple[str, ...] = ()  # the parts it is meant to touch


@dataclass(frozen=True)
class Subject:
    """One gun, as the checks see it."""

    name: str
    parts: Mapping[str, m3.Manifold]
    leads: Mapping[str, Lead]
    lead_meshes: Mapping[str, m3.Manifold] = field(default_factory=dict)
    # Parts without the clips that give on their way in.
    bare: Mapping[str, m3.Manifold] = field(default_factory=dict)
    # Sockets drawn with their plugs on: without a lead they are `bare`.
    sockets: frozenset[str] = frozenset()
    contacts: tuple[Contact, ...] = ()
    passages: tuple[Passage, ...] = ()
    held: tuple[Held, ...] = ()
    pads: tuple[Pad, ...] = ()
    # The pins of the parts that leads are soldered to by hand.
    terminals: tuple[Terminal, ...] = ()
    # Each glue the steps use, by its `Fill`'s name.
    glues: Mapping[str, Glue] = field(default_factory=dict)
    # Each test the steps must make (a `Touch`'s name), with the leads whose
    # joints it tests.
    tests: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    # Spaces that must stay clear in the finished gun, by what they are for.
    rooms: Mapping[str, m3.Manifold] = field(default_factory=dict)
    # What its user needs room for.
    uses: tuple[Use, ...] = ()
    # Printed parts, in their print orientation.
    printed: Mapping[str, m3.Manifold] = field(default_factory=dict)

    def limit(self, a: str, b: str) -> float:
        """How far two parts may overlap."""
        return max((c.limit for c in self.contacts if c.holds(a, b)), default=0.0)

    def with_part(self, name: str, mesh: m3.Manifold) -> Subject:
        """The gun with one part changed: how faults are planted."""
        bare = dict(self.bare)
        if name in bare:
            bare[name] = mesh
        return replace(self, parts={**self.parts, name: mesh}, bare=bare)


@dataclass(frozen=True)
class Finding:
    """What a check found: which check, at which step, about which parts."""

    check: str
    parts: tuple[str, ...]
    detail: str
    plan: str = ""
    step: int = 0

    def text(self) -> str:
        where = f"{self.plan}, step {self.step}: " if self.step else ""
        return f"{self.check}: {where}{', '.join(self.parts)}: {self.detail}"


# -- the state of a gun at each step ---------------------------------------------------


@dataclass
class State:
    """What is where, as the walk goes."""

    group: dict[str, str] = field(default_factory=dict)  # part -> group
    laid: dict[str, str] = field(default_factory=dict)  # lead -> group
    joined: set[tuple[str, int]] = field(default_factory=set)
    offset: dict[str, Vec] = field(default_factory=dict)  # group -> held by
    loose: dict[str, Vec] = field(default_factory=dict)  # part -> away from home

    def plugged(self, part: str, leads: Mapping[str, Lead]) -> bool:
        """Whether any lead is joined to a part."""
        return any(leads[n].parts[e] == part for n, e in self.joined if n in leads)

    def members(self, group: str) -> list[str]:
        return [p for p, g in self.group.items() if g == group]

    def leads_of(self, parts: set[str], leads: Mapping[str, Lead]) -> Iterator:
        """(lead, its other end) for each lead joined to one of `parts`."""
        for name, lead in leads.items():
            for end in (0, 1):
                if (name, end) in self.joined and lead.parts[end] in parts:
                    yield name, 1 - end


def moving(action: Place, state: State) -> tuple[str, ...]:
    """The parts a Place moves: names, and `@group` for a bench group."""
    out: list[str] = []
    for w in action.what:
        out += state.members(w[1:]) if w.startswith("@") else [w]
    return tuple(out)


def walk(plan: Plan, subject: Subject) -> Iterator[tuple[int, Action, State]]:
    """Each action with the gun as it is just before it."""
    state = State()
    if plan.finished:
        state.group = dict.fromkeys(subject.parts, GUN)
        state.laid = dict.fromkeys(subject.leads, GUN)
        state.joined = {(n, e) for n in subject.leads for e in (0, 1)}
    for n, action in plan.actions():
        yield n, action, state
        match action:
            case Place():
                for p in moving(action, state):
                    state.group[p] = action.into
                    state.loose.pop(p, None)
                for w in action.what:
                    if w.startswith("@"):
                        state.offset.pop(w[1:], None)
            case Loose():
                state.group[action.part] = action.into
                state.loose[action.part] = action.at
            case Take():
                for p in action.what:
                    state.group.pop(p, None)
            case Unjoin():
                state.joined.discard((action.lead, action.end))
            case Lay():
                state.laid.update(dict.fromkeys(action.leads, action.into))
            case Join():
                state.joined.add((action.lead, action.end))
            case Offer():
                state.offset[action.group] = action.by
            case Drive():
                state.group.update(dict.fromkeys((action.screw, *action.also), GUN))


def complete(plan: Plan, subject: Subject) -> list[Finding]:
    """Every part placed once, every lead laid once, every end joined once,
    and nothing in the plan that the gun does not have."""
    parts: Counter = Counter()
    laid: Counter = Counter()
    joined: Counter = Counter()
    out = []
    state = State()
    for n, action, state in walk(plan, subject):
        match action:
            case Place():
                parts.update(w for w in action.what if not w.startswith("@"))
                for w in action.what:
                    if w.startswith("@") and not state.members(w[1:]):
                        detail = "is placed with nothing in it"
                        out.append(Finding("complete", (w,), detail, plan.name, n))
            case Drive():
                parts.update((action.screw, *action.also))
            case Lay():
                laid.update(action.leads)
            case Join():
                joined[(action.lead, action.end)] += 1

    def compare(kind: str, want, have: Counter, name=str) -> None:
        for w in want:
            if have[w] != 1:
                detail = f"{kind} {have[w]} times" if have[w] else f"never {kind}"
                out.append(Finding("complete", (name(w),), detail, plan.name))
        for h in set(have) - set(want):
            out.append(Finding("complete", (name(h),), "is not in the gun", plan.name))

    if not plan.finished:
        compare("placed", subject.parts, parts)
        # `walk` has done the last action by now.
        for part in subject.parts:
            if parts[part] == 1 and state.group.get(part, GUN) != GUN:
                detail = f"never leaves {state.group[part]!r} for the gun"
                out.append(Finding("complete", (part,), detail, plan.name))
        compare("laid", subject.leads, laid)
        ends = [(n, e) for n in subject.leads for e in (0, 1)]

        def end_name(w):
            lead = subject.leads.get(w[0])
            return f"{w[0]}, at {lead.parts[w[1]]}" if lead else w[0]

        compare("joined", ends, joined, end_name)
    return out

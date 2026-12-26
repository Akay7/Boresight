"""Whether the steps come in an order that works where nothing collides:
glue, tests, and joints made before their wires are in place; and whether
each joint is on the pin it should be."""

from __future__ import annotations

import math
from collections import Counter

import manifold3d as m3

from boresight_case.buildability.plan import (
    GUN,
    Fill,
    Finding,
    Join,
    Lay,
    Plan,
    Subject,
    Terminal,
    Touch,
    walk,
)
from boresight_case.buildability.registry import Case, check

ON_PIN = 1.0  # mm: a joint this near a pin's point is on that pin


def _glue(plan: Plan, subject: Subject) -> list[Finding]:
    out = []
    used: Counter = Counter()
    last = sum(1 for _ in plan.actions())
    for at, (n, action, state) in enumerate(walk(plan, subject), 1):
        if not isinstance(action, Fill):
            continue
        used[action.what] += 1
        need = subject.glues.get(action.what)
        if need is None:
            out.append(
                Finding("order", (action.what,), "is not in the gun", plan.name, n)
            )
            continue
        missing = [p for p in need.after if state.group.get(p) != GUN]
        if missing:
            detail = f"is glued before {', '.join(missing)} is in"
            out.append(Finding("order", (action.what,), detail, plan.name, n))
        if need.last and at != last:
            detail = "is glued before the last thing is done, and cannot be undone"
            out.append(Finding("order", (action.what,), detail, plan.name, n))
    for what in subject.glues:
        if used[what] != 1:
            detail = f"is glued {used[what]} times" if used[what] else "is never glued"
            out.append(Finding("order", (what,), detail, plan.name))
    return out


def _tests(plan: Plan, subject: Subject) -> list[Finding]:
    """Each test is made, when everything it tests is joined."""
    out = []
    made = set()
    for n, action, state in walk(plan, subject):
        if not (isinstance(action, Touch) and action.what in subject.tests):
            continue
        made.add(action.what)
        open_ends = [
            name
            for name in subject.tests[action.what]
            if not {(name, 0), (name, 1)} <= state.joined
        ]
        if open_ends:
            detail = f"is tested before {', '.join(open_ends)} is joined"
            out.append(Finding("order", (action.what,), detail, plan.name, n))
    for what in subject.tests:
        if what not in made:
            out.append(Finding("order", (what,), "is never tested", plan.name))
    return out


def _joints(plan: Plan, subject: Subject) -> list[Finding]:
    """A lead that is laid into the gun is there before it is joined to a
    part that is, and what is on its other end is in the gun too."""
    out = []
    laid_later = {
        name
        for _, action in plan.actions()
        if isinstance(action, Lay) and action.out and action.into == GUN
        for name in action.leads
    }
    for n, action, state in walk(plan, subject):
        if not isinstance(action, Join) or action.lead not in subject.leads:
            continue
        part = subject.leads[action.lead].parts[action.end]
        if state.group.get(part) != GUN or action.lead not in laid_later:
            continue
        if state.laid.get(action.lead) != GUN:
            detail = f"is joined to {part} before it is laid in"
            out.append(Finding("order", (action.lead,), detail, plan.name, n))
    return out


@check("order")
def order(case: Case) -> list[Finding]:
    """Glue goes on when its parts are in, the last glue last; each test is
    made when it can tell something; wires are in before they are joined."""
    plan, subject = case.build, case.subject
    return [
        *_glue(plan, subject),
        *_tests(plan, subject),
        *_joints(plan, subject),
    ]


def _nearest(subject: Subject, part: str, at) -> tuple[Terminal, float] | None:
    pins = [t for t in subject.terminals if t.part == part]
    if not pins:
        return None
    pin = min(pins, key=lambda t: math.dist(t.at, at))
    return pin, math.dist(pin.at, at)


@check("joints")
def joints(case: Case) -> list[Finding]:
    """Each lead ends on a pin of its part, the pin carries what the lead
    does, and two leads on one pin carry the same."""
    out = []
    subject = case.subject
    for pin in subject.terminals:
        ball = m3.Manifold.sphere(0.3, 12).translate(list(pin.at))
        if ball.min_gap(subject.parts[pin.part], 2.0) > 0.3:
            detail = "is not where the part has its pin: is it turned round?"
            out.append(Finding("joints", (pin.part, pin.name), detail))
    on: dict[tuple[str, str], tuple[str, str]] = {}
    for name, lead in subject.leads.items():
        if len(lead.ways) != 1:
            continue
        for part, at in zip(lead.parts, lead.ends, strict=True):
            found = _nearest(subject, part, at)
            if found is None:
                continue
            pin, off = found
            net = lead.ways[0]
            if off > ON_PIN:
                detail = f"ends {off:.1f} mm from the nearest pin, {pin.name}"
                out.append(Finding("joints", (name, part), detail))
                continue
            if pin.net and pin.net != net:
                detail = f"carries {net} and ends on {pin.name}"
                out.append(Finding("joints", (name, part), detail))
            other, theirs = on.setdefault((part, pin.name), (name, net))
            if theirs != net:
                detail = (
                    f"carries {net}, on one pin with {other}, which carries {theirs}"
                )
                out.append(Finding("joints", (name, part), detail))
    return out

"""The checks, each with the faults it must catch.

A check takes a `Case` and returns findings. A fault takes a sound case and
returns it broken. `tests/test_buildability.py` plants every fault and
fails if its check stays quiet, or if a check has no fault.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace

from boresight_case.buildability.plan import Finding, Plan, Subject


@dataclass(frozen=True)
class Case:
    """A gun with its plans, and its netlist if it has one."""

    subject: Subject
    build: Plan
    service: tuple[Plan, ...] = ()
    netlist: object | None = None

    @property
    def plans(self) -> tuple[Plan, ...]:
        return (self.build, *self.service)

    def broken(self, **changes) -> Case:
        return replace(self, **changes)


@dataclass(frozen=True)
class Fault:
    name: str
    base: str  # the sound case it starts from, by name in the tests
    plant: Callable[[Case], Case]
    names: tuple[str, ...]  # what the finding must name


@dataclass
class Check:
    name: str
    run: Callable[[Case], list[Finding]]
    faults: list[Fault] = field(default_factory=list)


CHECKS: dict[str, Check] = {}


def check(name: str):
    """Registers a check under `name`."""

    def add(run):
        if name in CHECKS:
            raise ValueError(f"two checks are named {name!r}")
        CHECKS[name] = Check(name, run)
        return run

    return add


def fault(check_name: str, name: str, base: str, *names: str):
    """Registers a fault `check_name` must catch, naming `names`."""

    def add(plant):
        CHECKS[check_name].faults.append(Fault(name, base, plant, names))
        return plant

    return add


def run_all(case: Case) -> list[Finding]:
    load()
    return [f for c in CHECKS.values() for f in c.run(case)]


def load() -> None:
    """Registers every check and every planted fault."""
    from boresight_case.buildability import faults  # noqa: F401

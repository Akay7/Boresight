"""One gun, or many, through every check: what is known, and what is new."""

from __future__ import annotations

import os
from collections.abc import Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from multiprocessing import get_context

from boresight_case.buildability import registry
from boresight_case.buildability.known import Known, sort
from boresight_case.buildability.plan import Finding
from boresight_case.buildability.use import measured
from boresight_case.config import Config, Printer

WORKERS = 8  # each holds one gun's solids: about 1 GB

NOT_CHECKED = (
    "whether a cable or a wire springs back, how glue and hot glue hold, how "
    "parts feel in the hand, and what the text assumes its reader knows. "
    "REVIEW.md is for those."
)


@dataclass(frozen=True)
class Report:
    gun: str
    known: tuple[tuple[Known, Finding], ...]
    new: tuple[Finding, ...]
    uses: tuple[str, ...] = ()  # how much room each use of it has

    def text(self) -> str:
        """Each problem in the order it is met, the known ones marked."""
        room = [f"  {u}" for u in self.uses]
        if room:
            room.insert(0, "Room in the finished gun:")
        if not self.known and not self.new:
            return "\n".join([f"{self.gun}: no problems found", *room])
        found = [(f, "") for f in self.new]
        found += [(f, f" [known: {k.id}]") for k, f in self.known]
        found.sort(key=lambda fk: (fk[0].plan, fk[0].step, fk[0].check, fk[0].parts))
        head = f"{self.gun}: problems: {len(self.new)} new, {len(self.known)} known"
        # The gun's own name heads the list; a step needs no more of it.
        return "\n".join(
            [head, *(f"  {_line(self.gun, f)}{mark}" for f, mark in found), *room]
        )


def _line(gun: str, f: Finding) -> str:
    return f.text().replace(f"{gun}, step", "step").replace(f"{gun}: ", "")


def _report(case: registry.Case) -> Report:
    name = case.subject.name
    old, new = sort(name, registry.run_all(case))
    uses = tuple(
        f"{u.name}: {'at least ' if size >= u.most else ''}{size:g} {u.unit} "
        f"(needs {u.needs:g})"
        for u, size, _ in measured(case)
    )
    return Report(name, tuple(old), tuple(new), uses)


def modular(cfg: Config, covers: bool = True) -> Report:
    from boresight_case.buildability.plans.modular import case

    return _report(case(cfg, covers))


def small(printer: Printer) -> Report:
    """Its plan's checks, and those of its own shape that a build runs."""
    from boresight_case.buildability.plans.small import case
    from boresight_case.small.assembly import build
    from boresight_case.small.checks import everything

    report = _report(case(printer))
    shape = tuple(
        Finding(p.check, tuple(p.parts), p.detail) for p in everything(build(printer))
    )
    return replace(report, new=(*report.new, *shape))


def many(
    configs: Iterable[Config], covers: Iterable[bool] = (), workers: int = WORKERS
) -> Iterator[Report]:
    """Each configuration's report, in order, several at a time; `covers`
    says of each whether it wears its covers (all do, if left out)."""
    configs = list(configs)
    covers = list(covers) or [True] * len(configs)
    # Fresh processes: the CAD kernel does not survive a fork.
    with ProcessPoolExecutor(
        max(1, min(workers, os.cpu_count() or 1, len(configs))),
        mp_context=get_context("spawn"),
    ) as pool:
        yield from pool.map(modular, configs, covers)

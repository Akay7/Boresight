"""Faults that are known and not fixed yet.

`known_faults.toml` lists them. A finding that matches one is known; every
other finding is new and fails the suite, and so does an entry that matches
nothing any more.
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from fnmatch import fnmatchcase
from functools import cache
from pathlib import Path

from boresight_case.buildability.plan import Finding

FILE = Path(__file__).with_name("known_faults.toml")


@dataclass(frozen=True)
class Known:
    id: str
    what: str  # said to the builder
    check: str
    parts: tuple[str, ...]  # patterns, for the finding's parts in order
    guns: tuple[str, ...]  # patterns, for the gun's name
    danger: bool = False  # it can damage hardware

    def matches(self, gun: str, f: Finding) -> bool:
        return (
            f.check == self.check
            and any(fnmatchcase(gun, g) for g in self.guns)
            and len(self.parts) <= len(f.parts)
            and all(
                fnmatchcase(p, q) for p, q in zip(f.parts, self.parts, strict=False)
            )
        )


def read(path: Path = FILE) -> tuple[Known, ...]:
    out = []
    for entry in tomllib.loads(path.read_text()).get("fault", []):
        for match in entry["matches"]:
            out.append(
                Known(
                    entry["id"],
                    entry["what"],
                    match["check"],
                    tuple(match["parts"]),
                    tuple(entry["guns"]),
                    entry.get("danger", False),
                )
            )
    return tuple(out)


@cache
def known() -> tuple[Known, ...]:
    return read()


def sort(
    gun: str, findings: Iterable[Finding], faults: Iterable[Known] | None = None
) -> tuple[list[tuple[Known, Finding]], list[Finding]]:
    """(known, new) findings of a gun."""
    faults = tuple(known() if faults is None else faults)
    old, new = [], []
    for f in findings:
        match = next((k for k in faults if k.matches(gun, f)), None)
        if match:
            old.append((match, f))
        else:
            new.append(f)
    return old, new


def of_gun(gun: str) -> list[tuple[str, str, bool]]:
    """(id, what, danger) of each known fault of a gun, dangers first,
    without running any check."""
    out = {
        k.id: (k.id, k.what, k.danger)
        for k in known()
        if any(fnmatchcase(gun, g) for g in k.guns)
    }
    return sorted(out.values(), key=lambda f: not f[2])

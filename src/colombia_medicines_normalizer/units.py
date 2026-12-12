"""The units of the CUM, written as UCUM codes.

Two files make the list:

- `units.csv` has one row per UCUM code that a unit of the CUM leads to,
  with its name in Spanish and whether the FDA's list of UCUM codes has it.
- `unit_variants.csv` has each unit as the CUM writes it, with the UCUM code
  it leads to and a flag for what is special about the text.

A code says what the text says and no more: "million IU" is 10*6.[iU], and
the amount is not converted. `check` lists every rule the two files break
against the source lists.
"""

import csv
from collections import defaultdict
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

from colombia_medicines_normalizer import sources
from colombia_medicines_normalizer.forms import key
from colombia_medicines_normalizer.sources import CumUnit, FdaUnit

DEFAULT_DIR = Path(__file__).parent / "data" / "units"
UNITS = "units.csv"
VARIANTS = "unit_variants.csv"
SOURCES = ("fda", "ucum")
FLAGS = (
    "",
    "typo",
    "encoding",
    "generic",
    "incomplete",
    "log10",
    "not_a_unit",
    "unclear",
)
# A text with one of these flags leads to no unit.
NO_UNIT = ("not_a_unit", "unclear")
REVIEWED = ("yes", "no")


class UnitsError(Exception):
    """A file of the list does not have the expected columns."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = tuple(problems)


@dataclass(frozen=True)
class Unit:
    """A UCUM code that a unit of the CUM leads to.

    `source` is `fda` when the FDA's list of UCUM codes has the code, with
    its NCI code in `fda_code`, and `ucum` when only UCUM has it.
    """

    ucum: str
    name: str
    source: str
    fda_code: str
    note: str
    reviewed: str


@dataclass(frozen=True)
class Variant:
    """A unit as the CUM writes it, and the UCUM code it leads to.

    `ucum` is empty only for a text flagged `not_a_unit` or `unclear`.
    """

    text: str
    ucum: str
    flag: str
    note: str
    reviewed: str


FILES: dict[str, type] = {UNITS: Unit, VARIANTS: Variant}


def read(folder: Path = DEFAULT_DIR) -> tuple[list[Unit], list[Variant]]:
    """Read the units and their variants. Raises `UnitsError`."""
    return _read(folder, UNITS, Unit), _read(folder, VARIANTS, Variant)


def check(
    folder: Path = DEFAULT_DIR, source_dir: Path = sources.DEFAULT_DEST
) -> list[str]:
    """Every rule the list in `folder` breaks; empty if it breaks none."""
    units, variants = read(folder)
    cum: list[CumUnit] = sources.read_list(source_dir, "cum_units.csv")
    fda: list[FdaUnit] = sources.read_list(source_dir, "fda_units.csv")
    used = {variant.ucum for variant in variants}
    return [
        *_check_units(units, {row.ucum: row.code for row in fda}, used),
        *_check_variants(variants, {unit.ucum for unit in units}, cum),
    ]


def _read(folder: Path, name: str, kind: type) -> list[Any]:
    columns = [field.name for field in fields(kind)]
    with (folder / name).open(encoding="utf-8", newline="") as file:
        rows = csv.reader(file)
        if next(rows, []) != columns:
            raise UnitsError([f"{name}: the columns should be {', '.join(columns)}"])
        return [kind(*row) for row in rows]


def _check_units(units: list[Unit], fda: dict[str, str], used: set[str]) -> list[str]:
    problems: list[str] = []
    seen_codes: set[str] = set()
    seen_names: set[str] = set()
    for unit in units:
        name = repr(unit.ucum)
        if unit.ucum in seen_codes:
            problems.append(f"{name}: the code is repeated")
        if unit.name in seen_names:
            problems.append(f"{name}: the name {unit.name!r} is repeated")
        seen_codes.add(unit.ucum)
        seen_names.add(unit.name)
        if unit.reviewed not in REVIEWED:
            problems.append(
                f"{name}: reviewed should be yes or no, not {unit.reviewed!r}"
            )
        if unit.source not in SOURCES:
            problems.append(f"{name}: unknown source {unit.source!r}")
        elif unit.ucum in fda and unit.source != "fda":
            problems.append(f"{name}: source should be 'fda': the FDA lists it")
        elif unit.ucum not in fda and unit.source != "ucum":
            problems.append(
                f"{name}: source should be 'ucum': the FDA does not list it"
            )
        expected = fda.get(unit.ucum, "")
        if unit.fda_code != expected:
            problems.append(f"{name}: fda_code should be {expected!r}")
        if unit.ucum not in used:
            problems.append(f"{name}: no text leads to it")
    return problems


def _check_variants(
    variants: list[Variant], codes: set[str], cum: list[CumUnit]
) -> list[str]:
    problems: list[str] = []
    count: dict[str, int] = defaultdict(int)
    leads: dict[str, set[str]] = defaultdict(set)
    for variant in variants:
        name = repr(variant.text)
        count[variant.text] += 1
        if variant.flag not in FLAGS:
            problems.append(f"{name}: unknown flag {variant.flag!r}")
        if variant.reviewed not in REVIEWED:
            problems.append(
                f"{name}: reviewed should be yes or no, not {variant.reviewed!r}"
            )
        if variant.flag in NO_UNIT:
            if variant.ucum:
                problems.append(
                    f"{name}: flagged {variant.flag}, so it leads to no unit"
                )
            if variant.flag == "unclear" and not variant.note:
                problems.append(f"{name}: flagged unclear without a note saying why")
        elif not variant.ucum:
            problems.append(
                f"{name}: no unit; only a text flagged not_a_unit or unclear has none"
            )
        elif variant.ucum not in codes:
            problems.append(f"{name}: unknown unit {variant.ucum!r}")
        else:
            leads[key(variant.text)].add(variant.ucum)
    written = [row.unit for row in cum]
    for text in written:
        if not count.get(text):
            problems.append(f"{text!r}: no variant for this unit of the CUM")
        elif count[text] > 1:
            problems.append(f"{text!r}: the unit has {count[text]} variants")
    problems.extend(
        f"{text!r}: the CUM no longer has this unit"
        for text in count
        if text not in written
    )
    for text_key, targets in leads.items():
        if len(targets) > 1:
            problems.append(
                f"{text_key!r}: texts that read the same lead to different units: "
                + ", ".join(sorted(targets))
            )
    return problems

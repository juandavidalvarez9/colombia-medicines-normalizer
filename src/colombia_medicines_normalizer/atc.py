"""The ATC codes that the CUM declares for each active ingredient.

Three files, next to the list of ingredients:

- `ingredient_atc.csv` has one row per ingredient and code, with how many
  registrations declare it and a warning when the code may be another substance's.
- `atc_checks.csv` is written by hand: the pairs that the rule reads wrong, each
  with the evidence.
- `atc_retired.csv` is written by hand: the codes of the CUM that the ATC no longer
  uses.

Only products with one ingredient count: the code of a combination is not the code
of each of its ingredients. A code is published as the CUM declares it, also when it
is wrong: the warning is what changes. It has no warning only when something says
that it is the ingredient's: the CUM's own name for the code or a check by hand.

No name or description of the ATC is published, because the index of the WHO
Collaborating Centre cannot be copied.

`generate` makes the first file from the CUM and the other two. `check` lists every
rule the files break.
"""

import csv
import re
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

from colombia_medicines_normalizer import ingredients, sources
from colombia_medicines_normalizer.ingredients import Variant
from colombia_medicines_normalizer.sources import CumAtc

DEFAULT_DIR = ingredients.DEFAULT_DIR
ATC = "ingredient_atc.csv"
CHECKS = "atc_checks.csv"
RETIRED = "atc_retired.csv"
# Why a code may not be the ingredient's.
WARNINGS = (
    "",
    "malformed",
    "other_ingredient",
    "combination",
    "unconfirmed",
)
# What says whether a code is the ingredient's.
BASES = ("cum_name", "synonym", "misspelled", "group", "chembl", "who")
YES_NO = ("yes", "no")
# Words of an id that many ingredients share.
SHARED = sources.LINKS | {"Y", "CON", "EXTRACTO", "SECO", "HUMANA", "HUMANO"}
SHARED |= {"ALFA", "BETA"}
CODE = re.compile(r"[A-Z]\d{2}[A-Z]{2}\d{2}")


class AtcError(Exception):
    """A file of the list does not have the expected columns."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = tuple(problems)


@dataclass(frozen=True)
class IngredientAtc:
    """A code that the CUM declares for products with only this ingredient.

    `other` is the ingredient that the code names, when the warning is
    `other_ingredient` and the list has it. `basis` is what says that the code is
    the ingredient's, or that it is not when a check by hand gives the warning.
    """

    id: str
    atc: str
    registrations: int
    warning: str
    other: str
    basis: str
    retired: str
    split: str
    note: str
    reviewed: str


@dataclass(frozen=True)
class Check:
    """A pair looked up by hand: no `warning` when the code is the ingredient's."""

    id: str
    atc: str
    warning: str
    other: str
    basis: str
    evidence: str


@dataclass(frozen=True)
class Retired:
    """A code that the CUM declares and the ATC no longer uses."""

    atc: str


FILES: dict[str, type] = {ATC: IngredientAtc, CHECKS: Check, RETIRED: Retired}


def read(folder: Path = DEFAULT_DIR) -> list[IngredientAtc]:
    """Read the codes of the ingredients. Raises `AtcError`."""
    return _read(folder, ATC, IngredientAtc)


def read_by_hand(folder: Path = DEFAULT_DIR) -> tuple[list[Check], list[Retired]]:
    """Read the two files written by hand. Raises `AtcError`."""
    return _read(folder, CHECKS, Check), _read(folder, RETIRED, Retired)


# Making the list ----------------------------------------------------------------


@dataclass
class _Pair:
    registrations: int = 0
    held_out: int = 0
    named: bool = False


@dataclass
class _Use:
    """How the registrations that are not held out use a code."""

    alone: int = 0
    combined: int = 0


def generate(
    products: Iterable[CumAtc],
    variants: Iterable[Variant],
    same_as: Mapping[str, str],
    checks: Iterable[Check] = (),
    retired: Collection[str] = (),
    kept: Iterable[IngredientAtc] = (),
) -> list[IngredientAtc]:
    """The list, in the order of the ingredients and their codes.

    What a code is mostly used for is learned without the registrations held out.
    `kept` is the list as it is: a reviewed row that does not change stays reviewed.
    """
    leads = {
        row.text: (same_as.get(row.ingredient, row.ingredient), row.flag)
        for row in variants
    }
    pairs: dict[tuple[str, str], _Pair] = defaultdict(_Pair)
    uses: dict[str, _Use] = defaultdict(_Use)
    owners: dict[str, Counter[str]] = defaultdict(Counter)
    for row in products:
        if not row.atc:
            continue
        found = _ingredients(sources.split_texts(row.ingredients), leads)
        known = row.registrations - row.held_out_registrations
        if len(found) == 1:
            uses[row.atc].alone += known
            pair = pairs[next(iter(found)), row.atc]
            pair.registrations += row.registrations
            pair.held_out += row.held_out_registrations
            pair.named = pair.named or bool(row.named)
        else:
            uses[row.atc].combined += known
        if known:
            for owner in _ingredients(sources.split_texts(row.named), leads):
                owners[row.atc][owner] += known
    by_hand = {(row.id, row.atc): row for row in checks}
    reviewed = {
        (row.id, row.atc, row.warning, row.other)
        for row in kept
        if row.reviewed == "yes"
    }
    rows = []
    for (each, code), pair in sorted(pairs.items()):
        if not each:
            continue
        warning, other = _warning(each, code, pair, owners[code], uses[code])
        basis, note = "" if warning else "cum_name", ""
        if fixed := by_hand.get((each, code)):
            warning, other = fixed.warning, fixed.other
            basis, note = fixed.basis, fixed.evidence
        rows.append(
            IngredientAtc(
                id=each,
                atc=code,
                registrations=pair.registrations,
                warning=warning,
                other=other,
                basis=basis,
                retired="yes" if code in retired else "no",
                split="held_out" if pair.held_out == pair.registrations else "train",
                note=note,
                reviewed="yes" if (each, code, warning, other) in reviewed else "no",
            )
        )
    return rows


def _ingredients(
    texts: Iterable[str], leads: Mapping[str, tuple[str, str]]
) -> frozenset[str]:
    """The ingredients of a product; "" stands for one that cannot be named."""
    return frozenset(leads[text][0] for text in texts if leads[text][1] != "not_active")


def _warning(
    each: str, code: str, pair: _Pair, owners: Counter[str], use: _Use
) -> tuple[str, str]:
    """The warning of a pair, and the ingredient that the code names."""
    if not CODE.fullmatch(code):
        return "malformed", ""
    ranked = sorted(filter(None, owners), key=lambda owner: (-owners[owner], owner))
    # "ESZOPICLONA (ISOMERO DE LA ZOPICLONA)" also has the name of zopiclone.
    if pair.named and (not ranked or _akin(each, ranked[0])):
        return "", ""
    if others := [owner for owner in ranked if owner != each]:
        return "other_ingredient", others[0]
    if use.combined > use.alone:
        return "combination", ""
    return "unconfirmed", ""


def _akin(one: str, other: str) -> bool:
    """Whether two ids share a word that is not a salt, or one has all of the other."""
    words = [set(each.upper().split("-")) - SHARED for each in (one, other)]
    salts = sources.SALT_WORDS
    return (
        bool((words[0] - salts) & (words[1] - salts))
        or words[0] <= words[1]
        or words[1] <= words[0]
    )


# Checking the list ----------------------------------------------------------------


def _make(folder: Path, source_dir: Path, kept: Sequence[IngredientAtc]) -> list[Any]:
    products: list[CumAtc] = sources.read_list(source_dir, "cum_atc.csv")
    rows, variants, _ = ingredients.read(folder)
    checks, retired = read_by_hand(folder)
    return generate(
        products,
        variants,
        ingredients.current(rows),
        checks,
        {row.atc for row in retired},
        kept,
    )


def write(folder: Path = DEFAULT_DIR, source_dir: Path = sources.DEFAULT_DEST) -> int:
    """Make the list again in `folder`; returns its number of rows.

    Raises `AtcError`, and writes nothing, when a reviewed row would be lost.
    """
    kept = read(folder) if (folder / ATC).exists() else []
    made = _make(folder, source_dir, kept)
    still = {(row.id, row.atc) for row in made if row.reviewed == "yes"}
    lost = [
        f"{row.id} {row.atc}: is reviewed and would change"
        for row in kept
        if row.reviewed == "yes" and (row.id, row.atc) not in still
    ]
    if lost:
        raise AtcError(lost)
    (folder / ATC).write_text(
        ingredients.to_csv(made, IngredientAtc), encoding="utf-8", newline=""
    )
    return len(made)


def check(
    folder: Path = DEFAULT_DIR, source_dir: Path = sources.DEFAULT_DEST
) -> list[str]:
    """Every rule the list in `folder` breaks; empty if it breaks none."""
    rows = read(folder)
    current = {row.id for row in ingredients.read(folder)[0] if not row.same_as}
    checks, retired = read_by_hand(folder)
    problems = [
        *_check_rows(rows, current),
        *_check_checks(checks, rows, current),
        *_check_retired(retired, rows),
    ]
    if not problems and rows != _make(folder, source_dir, rows):
        problems.append(
            f"{ATC}: is not what the CUM and the files by hand give; run `colnorm atc`"
        )
    return problems


def _check_rows(rows: list[IngredientAtc], current: set[str]) -> list[str]:
    problems: list[str] = []
    count = Counter((row.id, row.atc) for row in rows)
    for row in rows:
        pair = f"{row.id} {row.atc}"
        if count[row.id, row.atc] > 1:
            problems.append(f"{pair}: is repeated")
        if row.warning not in WARNINGS:
            problems.append(f"{pair}: unknown warning {row.warning!r}")
        for each in filter(None, (row.id, row.other)):
            if each not in current:
                problems.append(f"{pair}: {each!r} is not a current ingredient")
        if (row.warning == "malformed") == bool(CODE.fullmatch(row.atc)):
            problems.append(f"{pair}: the warning does not fit the shape of the code")
        # What no source confirms never goes without a warning.
        if not row.warning and row.basis not in BASES:
            problems.append(f"{pair}: has no warning and nothing says it is right")
        if row.other and row.warning != "other_ingredient":
            problems.append(f"{pair}: names another ingredient without that warning")
        for value in (row.retired, row.reviewed):
            if value not in YES_NO:
                problems.append(f"{pair}: {value!r} should be yes or no")
    return problems


def _check_checks(
    checks: list[Check], rows: list[IngredientAtc], current: set[str]
) -> list[str]:
    problems: list[str] = []
    pairs = {(row.id, row.atc) for row in rows}
    count = Counter((row.id, row.atc) for row in checks)
    for row in checks:
        pair = f"{row.id} {row.atc}"
        if count[row.id, row.atc] > 1:
            problems.append(f"{pair}: has more than one check")
        if (row.id, row.atc) not in pairs:
            problems.append(f"{pair}: the CUM does not declare the pair of this check")
        if row.warning not in WARNINGS:
            problems.append(f"{pair}: unknown warning {row.warning!r} in the check")
        if row.other and row.other not in current:
            problems.append(f"{pair}: {row.other!r} is not a current ingredient")
        if row.basis not in BASES[1:]:
            problems.append(f"{pair}: unknown basis {row.basis!r} of the check")
        if not row.evidence:
            problems.append(f"{pair}: the check gives no evidence")
    return problems


def _check_retired(retired: list[Retired], rows: list[IngredientAtc]) -> list[str]:
    declared = {row.atc for row in rows}
    count = Counter(row.atc for row in retired)
    return [
        f"{row.atc}: is retired but no ingredient declares it, or is repeated"
        for row in retired
        if row.atc not in declared or count[row.atc] > 1
    ]


def _read(folder: Path, name: str, kind: type) -> list[Any]:
    columns = fields(kind)
    with (folder / name).open(encoding="utf-8", newline="") as file:
        rows = csv.reader(file)
        header = [column.name for column in columns]
        if next(rows, []) != header:
            raise AtcError([f"{name}: the columns should be {', '.join(header)}"])
        return [
            kind(
                *(
                    int(value) if column.type is int else value
                    for column, value in zip(columns, row, strict=True)
                )
            )
            for row in rows
        ]

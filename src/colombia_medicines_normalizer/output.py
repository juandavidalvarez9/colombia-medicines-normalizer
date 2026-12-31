"""Shows what the normalizer reads: as text for a person, as JSON and as a CSV file."""

import csv
import json
from collections.abc import Callable, Iterator
from dataclasses import asdict, astuple, fields
from pathlib import Path

from colombia_medicines_normalizer.normalizer import BRAND, Component, Normalized

PARTS = tuple(field.name for field in fields(Component))
COLUMNS = ("row", "text", *PARTS, "form", "form_name", "form_text", "brand", "missing")


class InputError(Exception):
    """The file with the descriptions cannot be used."""


def show(read: Normalized) -> str:
    """What a description says, one line for each datum, and why one is missing."""
    lines = [read.text]
    for part in read.components:
        name = part.name or "(no ingredient)"
        if part.found == BRAND:
            name += f" (through the brand {read.brand})"
        amount = _amount(part.amount, part.unit)
        if part.per_unit:
            amount += f" in {_amount(part.per_amount, part.per_unit)}"
        if part.reference_amount:
            reference = _amount(part.reference_amount, part.reference_unit)
            amount = f"{amount} equivalent to {reference}".strip()
        lines.append(f"  {name}{': ' if amount else ''}{amount}")
    if read.form:
        lines.append(f"  Form: {read.form_name}")
    lines += [f"  No {datum}: {reason}" for datum, reason in read.missing.items()]
    return "\n".join(lines)


def as_json(read: Normalized) -> str:
    """Every datum of a description, as the test page reads it."""
    return json.dumps(asdict(read), ensure_ascii=False)


def _amount(amount: str, unit: str) -> str:
    return f"{amount} {unit}".strip()


def write(
    source: Path, column: str, dest: Path, method: Callable[[str], Normalized]
) -> tuple[int, int]:
    """Read a column of a CSV file and write one row for each ingredient or amount.

    A description that says neither has one row, so none is lost. Returns how many
    descriptions were read and how many rows were written.
    """
    if dest.exists() and dest.resolve() == source.resolve():
        raise InputError("the output would replace the input")
    with source.open(encoding="utf-8-sig", newline="") as file:
        rows = csv.DictReader(file)
        if column not in (rows.fieldnames or ()):
            found = ", ".join(rows.fieldnames or ()) or "no columns"
            raise InputError(f"{source.name} has no column {column!r}, it has {found}")
        texts = [row[column] or "" for row in rows]
    written = 0
    with dest.open("w", encoding="utf-8", newline="") as file:
        out = csv.writer(file, lineterminator="\n")
        out.writerow(COLUMNS)
        for number, text in enumerate(texts, start=1):
            for line in _lines(method(text)):
                out.writerow((number, text, *line))
                written += 1
    return len(texts), written


def _lines(read: Normalized) -> Iterator[tuple[str, ...]]:
    missing = "; ".join(f"{datum}: {reason}" for datum, reason in read.missing.items())
    for part in read.components or (Component(),):
        yield (
            *astuple(part),
            *(read.form, read.form_name, read.form_text, read.brand, missing),
        )

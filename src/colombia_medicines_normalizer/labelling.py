"""The descriptions with the labels that measure the normalizer.

A label says what the text of a description says, by the guide in
`docs/labelling-guide.md`. The files are next to this module, in `data/labelling`:

- `descriptions.csv` has the 300 descriptions, drawn from the registrations held out
  of the lists: 200 names of products and 100 long texts of the composition.
- `labels.csv` has one row for each description and `label_components.csv` one for each
  substance or amount that it says.
- `label_evidence.csv` has, for each datum, what each of two readings said, which one
  the label follows and whether the CUM goes with it.
- `read_texts.csv` has the texts that were read while the lists were built. None of
  them can be drawn.

There are two sets with the same files. The first one, in that folder, measured the
first version of the rules, and its errors were read to correct them. The second one, in
`second`, was drawn before that and measures them again.

`draw` picks the descriptions, always the same for one release of the CUM. No code makes
the labels, and `check` says every rule that they break. They come from a language
model, not from a person: the data card has how, and what that means for a measure.
"""

import csv
import hashlib
import re
from collections.abc import Collection, Iterable, Sequence
from dataclasses import astuple, dataclass, fields
from pathlib import Path
from typing import Any

import duckdb
from colombia_medicines_catalog.sql import quote_text

from colombia_medicines_normalizer import forms, sources, units
from colombia_medicines_normalizer.ingredient_rules import plain

DEFAULT_DIR = Path(__file__).parent / "data" / "labelling"
SECOND_DIR = DEFAULT_DIR / "second"
DESCRIPTIONS = "descriptions.csv"
LABELS = "labels.csv"
COMPONENTS = "label_components.csv"
EVIDENCE = "label_evidence.csv"
READ_TEXTS = "read_texts.csv"
GROUPS = ("product", "composition")
YES_NO = ("yes", "no")

# Each set by its name, with its folder and the word that decides its order.
SETS = {
    "first": (DEFAULT_DIR, "labelled-set-1"),
    "second": (SECOND_DIR, "labelled-set-2"),
}
SEED = SETS["first"][1]
PRODUCTS = 200
COMPOSITIONS = 100
# A long text: of the texts with an equivalence, about half are this long.
LONG = 60

# What is labelled in each group of texts, one row of the evidence for each.
FIELDS = {"product": ("names", "amounts", "form"), "composition": ("names", "amounts")}
SOURCES = ("both", "first", "second", "neither")
CUM = (
    *("agrees", "other_side", "less_exact", "differs"),
    *("silent", "not_written", "same_text"),
)
# A unit that is not in the list of units is kept as written, after this.
OTHER = "other: "
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
VOLUME = re.compile(r"\s*(?:ML|MILILITROS?|L|LITROS?)(?![A-Z0-9])")


class LabellingError(Exception):
    """A file of the labelled set cannot be read or used."""

    def __init__(self, problems: Sequence[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = tuple(problems)


@dataclass(frozen=True)
class Description:
    """A description to label.

    `known` is `yes` when a registration that is not held out has the same text, so
    the lists were built with it.
    """

    id: str
    group: str
    text: str
    registration: str
    known: str


@dataclass(frozen=True)
class ReadText:
    """A text of a held-out registration that was read while building the lists."""

    group: str
    text: str
    sample: str


@dataclass(frozen=True)
class Label:
    """What the text of a description says as a whole.

    `registered` is not in the text: it has the substances that the CUM registers for a
    product, to compare the ones found through a brand.
    """

    id: str
    form: str
    other_form: str
    registered: str
    doubt: str
    note: str


@dataclass(frozen=True)
class Component:
    """What the text says of one substance. An empty string is something not there.

    A name of a product has one amount for each substance, with what it comes in when
    the text says it. A text of the composition has the amount before "equivalente a"
    and, in `reference_amount`, the one after it.
    """

    id: str
    position: str
    name: str
    amount: str
    unit: str
    per_amount: str
    per_unit: str
    reference_amount: str
    reference_unit: str


@dataclass(frozen=True)
class Evidence:
    """Where one datum of a label comes from.

    `source` says which of the two readings it follows and `cum`, whether the CUM goes
    with it.
    """

    id: str
    field: str
    first: str
    second: str
    source: str
    cum: str
    note: str


FILES: dict[str, type] = {
    DESCRIPTIONS: Description,
    LABELS: Label,
    COMPONENTS: Component,
    EVIDENCE: Evidence,
    READ_TEXTS: ReadText,
}


# Drawing the descriptions -------------------------------------------------------


def draw(
    release: Path, read_texts: Iterable[ReadText], seed: str = SEED
) -> list[Description]:
    """The descriptions to label, always the same for one release.

    The names come from registrations drawn at random among the held out, one from
    each. The composition texts are drawn among the long ones with an equivalence
    that only held-out registrations have. A text that was read is never drawn, nor
    any name of a registration with one.
    """
    read: dict[str, set[str]] = {group: set() for group in GROUPS}
    for row in read_texts:
        read[row.group].add(plain(row.text))
    products = _products(release, read["product"], seed)
    compositions = _compositions(release, read["composition"], seed)
    problems = [
        f"the release has {len(found)} texts of {group} to draw from, not {wanted}"
        for group, found, wanted in (
            ("product", products, PRODUCTS),
            ("composition", compositions, COMPOSITIONS),
        )
        if len(found) < wanted
    ]
    if problems:
        raise LabellingError(problems)
    drawn = []
    for group, letter, found in (
        ("product", "N", products),
        ("composition", "C", compositions),
    ):
        ids = [f"{letter}{number:03}" for number in range(1, len(found) + 1)]
        for id, (text, registration, known) in zip(ids, found, strict=True):
            drawn.append(
                Description(
                    id=id,
                    group=group,
                    text=text,
                    registration=registration,
                    known="yes" if known else "no",
                )
            )
    return drawn


def _products(
    release: Path, read: Collection[str], seed: str
) -> list[tuple[str, str, bool]]:
    names: dict[str, set[str]] = {}
    known = set()
    for number, text in _texts(release, "presentaciones", "producto"):
        if sources.held_out(number):
            names.setdefault(number, set()).add(text)
        else:
            known.add(plain(text))
    found: list[tuple[str, str, bool]] = []
    taken: set[str] = set()
    for number in sorted(names, key=lambda number: _rank(seed, "product", number)):
        texts = {plain(text): text for text in sorted(names[number], reverse=True)}
        if any(key in read for key in texts):
            continue
        free = [key for key in texts if key not in taken]
        if free:
            key = min(free, key=lambda key: _rank(seed, "product", number, key))
            taken.add(key)
            found.append((texts[key], number, key in known))
        if len(found) == PRODUCTS:
            break
    return found


def _compositions(
    release: Path, read: Collection[str], seed: str
) -> list[tuple[str, str, bool]]:
    numbers: dict[str, set[str]] = {}
    for number, text in _texts(release, "composicion", "principioactivo"):
        numbers.setdefault(text, set()).add(number)
    known = {
        plain(text)
        for text, found in numbers.items()
        if not all(map(sources.held_out, found))
    }
    pool = {
        plain(text): text
        for text in sorted(numbers, reverse=True)
        if len(text) >= LONG and "EQUI" in plain(text)
    }
    drawn = sorted(
        (key for key in pool if key not in known and key not in read),
        key=lambda key: _rank(seed, "composition", key),
    )
    return [(pool[key], min(numbers[pool[key]]), False) for key in drawn[:COMPOSITIONS]]


def _texts(release: Path, table: str, column: str) -> list[tuple[str, str]]:
    path = release / f"{table}.parquet"
    if not path.is_file():
        raise LabellingError([f"the release in {release} has no {path.name}"])
    with duckdb.connect() as connection:
        rows = connection.execute(
            f"SELECT DISTINCT expediente, {column} "
            f"FROM read_parquet({quote_text(path.as_posix())}) "
            f"WHERE {column} IS NOT NULL"
        ).fetchall()
    return [(str(number), str(text)) for number, text in rows]


def _rank(*parts: str) -> str:
    # A hash gives the same order in every version of Python; `random` may not.
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


# The files ----------------------------------------------------------------------


def read(name: str, folder: Path = DEFAULT_DIR) -> list[Any]:
    """The rows of one of the CSV files of the set."""
    kind = FILES[name]
    columns = [field.name for field in fields(kind)]
    with (folder / name).open(encoding="utf-8", newline="") as file:
        rows = csv.reader(file)
        if next(rows, []) != columns:
            raise LabellingError(
                [f"{name}: the columns should be {', '.join(columns)}"]
            )
        return [kind(*row) for row in rows]


def write(release: Path, folder: Path = DEFAULT_DIR, seed: str = SEED) -> int:
    """Draw the descriptions of a release into `folder` and return how many."""
    drawn = draw(release, read(READ_TEXTS, folder), seed)
    with (folder / DESCRIPTIONS).open("w", encoding="utf-8", newline="") as file:
        rows = csv.writer(file, lineterminator="\n")
        rows.writerow(field.name for field in fields(Description))
        rows.writerows(map(astuple, drawn))
    return len(drawn)


# The readings and the labels ----------------------------------------------------


def say_names(components: Iterable[Component]) -> str:
    """The substances of a label in one text, as the evidence has them."""
    return " + ".join(part.name for part in components if part.name)


def say_amounts(components: Iterable[Component]) -> str:
    """The amounts of a label in one text: "7.5 mg/5 mL + 5 ug/5 mL", or "5.5 g = 5 g"
    for the two sides of an equivalence."""
    found = []
    for part in components:
        text = f"{part.amount} {part.unit}".strip()
        if part.per_unit:
            text += f"/{part.per_amount} {part.per_unit}"
        if part.reference_amount:
            text += f" = {part.reference_amount} {part.reference_unit}"
        if text:
            found.append(text.strip())
    return " + ".join(found)


def same(field: str, one: str, other: str) -> bool:
    """Whether two readings of a datum say the same.

    The accents and the order of the substances do not count, nor the zeros at the end
    of a number.
    """
    return bool(_key(field, one) == _key(field, other))


def _key(field: str, text: str) -> Any:
    if field == "names":
        return sorted(sorted(plain(name).split()) for name in text.split(" + "))
    if field == "amounts":
        return re.sub(r"\.0+(?!\d)|(\.\d*[1-9])0+(?!\d)", r"\1", text)
    return plain(text)


def agreement(evidence: Iterable[Evidence]) -> dict[tuple[str, str], tuple[int, int]]:
    """In how many descriptions the two readings say the same, and of how many.

    For each group and field. Both are of the same model, so it says how steady they are
    and not whether they are right.
    """
    counts: dict[tuple[str, str], tuple[int, int]] = {}
    for row in evidence:
        key = (_group(row.id), row.field)
        equal, total = counts.get(key, (0, 0))
        equal += same(row.field, row.first, row.second)
        counts[key] = (equal, total + 1)
    return counts


def _group(id: str) -> str:
    return "product" if id.startswith("N") else "composition"


# Checking the set ---------------------------------------------------------------


def check(folder: Path = DEFAULT_DIR) -> list[str]:
    """Every rule the files of the set break; empty if they break none."""
    descriptions: list[Description] = read(DESCRIPTIONS, folder)
    components: dict[str, list[Component]] = {}
    for part in read(COMPONENTS, folder):
        components.setdefault(part.id, []).append(part)
    labels: list[Label] = read(LABELS, folder)
    evidence: list[Evidence] = read(EVIDENCE, folder)
    problems = _check_descriptions(descriptions, read(READ_TEXTS, folder))
    ids = [item.id for item in descriptions]
    if [label.id for label in labels] != ids:
        problems.append("the labels are not one for each description, in their order")
    if [(row.id, row.field) for row in evidence] != [
        (item.id, field)
        for item in descriptions
        for field in FIELDS.get(item.group, ())
    ]:
        problems.append("the evidence is not one row for each datum, in their order")
    problems += [
        f"{id}: a component of no description" for id in components.keys() - set(ids)
    ]
    texts = {item.id: item.text for item in descriptions}
    known_forms = {form.id for form in forms.read()[0]}
    known_units = {unit.ucum for unit in units.read()[0]}
    for label in labels:
        problems += _check_label(label, known_forms)
    for id, parts in components.items():
        problems += _check_components(id, texts.get(id, ""), parts, known_units)
    said = {label.id: label.form or label.other_form for label in labels}
    for row in evidence:
        parts = components.get(row.id, [])
        value = {"names": say_names(parts), "amounts": say_amounts(parts)}.get(
            row.field, said.get(row.id, "")
        )
        problems += _check_evidence(row, value)
    return problems


def _check_descriptions(
    descriptions: list[Description], read_texts: list[ReadText]
) -> list[str]:
    held = {(row.group, plain(row.text)) for row in read_texts}
    problems = []
    keys: set[tuple[str, str]] = set()
    for item in descriptions:
        key = (item.group, plain(item.text))
        if item.group not in GROUPS:
            problems.append(f"{item.id}: there is no group {item.group!r}")
        if key in keys:
            problems.append(f"{item.id}: the text is repeated")
        keys.add(key)
        if key in held:
            problems.append(f"{item.id}: the text was read while building the lists")
        if not sources.held_out(item.registration):
            problems.append(f"{item.id}: its registration is not held out")
        if item.known not in YES_NO:
            problems.append(f"{item.id}: known is yes or no")
    for group, wanted in (("product", PRODUCTS), ("composition", COMPOSITIONS)):
        found = sum(item.group == group for item in descriptions)
        if found != wanted:
            problems.append(f"{group}: there are {found} texts, not {wanted}")
    return problems


def _check_label(label: Label, known: Collection[str]) -> list[str]:
    problems = []
    if label.form and label.form not in known:
        problems.append(f"{label.id}: there is no form {label.form!r}")
    if label.form and label.other_form:
        problems.append(f"{label.id}: it has two forms")
    if label.doubt not in YES_NO or (label.doubt == "yes") != bool(label.note):
        problems.append(f"{label.id}: a doubt has a note, and only a doubt")
    if _group(label.id) == "product":
        if not label.registered:
            problems.append(f"{label.id}: what the CUM registers is missing")
    elif label.form or label.other_form or label.registered:
        problems.append(f"{label.id}: a text of the composition has no form")
    return problems


def _check_components(
    id: str, text: str, parts: list[Component], known: Collection[str]
) -> list[str]:
    problems = []
    # Some texts have a space inside a number: "4. 25".
    whole = re.sub(r"(\d[.,]) (?=\d)", r"\1", plain(text))
    written: dict[str, bool] = {}
    for match in NUMBER.finditer(whole):
        volume = bool(VOLUME.match(whole, match.end()))
        for number in _readings(match.group()):
            written[number] = written.get(number, True) and volume
    if [part.position for part in parts] != [str(n + 1) for n in range(len(parts))]:
        problems.append(f"{id}: the positions are not 1, 2, 3")
    for part in parts:
        pairs = (
            (part.amount, part.unit),
            (part.per_amount, part.per_unit),
            (part.reference_amount, part.reference_unit),
        )
        if not part.name and not any(amount for amount, _ in pairs):
            problems.append(f"{id}: a component says nothing")
        for amount, unit in pairs:
            if unit and not amount:
                problems.append(f"{id}: the unit {unit} has no amount")
            if unit and unit not in known and not unit.startswith(OTHER):
                problems.append(f"{id}: the unit {unit!r} is not in the list")
        for amount in (part.amount, part.reference_amount):
            if amount and amount not in written:
                problems.append(f"{id}: {amount} is not a number of the text")
            elif amount and written[amount]:
                problems.append(f"{id}: {amount} is a volume, not an amount")
        # In "1 MG/ML" the 1 of the mL is not written.
        if part.per_amount not in {"", "1", *written}:
            problems.append(f"{id}: {part.per_amount} is not a number of the text")
        other = part.per_unit if _group(id) != "product" else part.reference_amount
        if other:
            problems.append(f"{id}: it has a field of the other group")
    return problems


def _readings(number: str) -> set[str]:
    """The ways to read a number: "400.000" is 400000 or 400.000."""
    whole, *rest = re.split(r"[.,]", number)
    found = {whole + "".join(rest)}
    if rest:
        found.add(whole + "".join(rest[:-1]) + "." + rest[-1])
    return found


def _check_evidence(row: Evidence, value: str) -> list[str]:
    problems = []
    follows = (same(row.field, value, row.first), same(row.field, value, row.second))
    source = {
        (True, True): "both",
        (True, False): "first",
        (False, True): "second",
    }.get(follows, "neither")
    if row.source != source:
        problems.append(f"{row.id}: the source of {row.field} is {source}")
    if row.cum not in CUM:
        problems.append(f"{row.id}: there is no value {row.cum!r} for the CUM")
    if (row.cum == "not_written") != (not value):
        problems.append(f"{row.id}: {row.field} is not_written only when it is empty")
    if (row.source != "both" or row.cum == "differs") and not row.note:
        problems.append(f"{row.id}: the note does not say how {row.field} was settled")
    return problems

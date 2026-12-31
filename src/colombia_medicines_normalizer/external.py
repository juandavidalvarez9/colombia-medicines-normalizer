"""Measures the normalizer with data that its lists were not made from.

`docs/external-validation.md` says how, and was written before measuring. `read_lists`
compares it with two lists of INVIMA, and `weigh_sales` says how much of what is sold,
by the prices that SISMED publishes, has a CUM that the package takes to an
ingredient, a strength and a form. `rereading_report` has what one correction changed.

INVIMA does not let its lists be copied, so the package has only the counts of each
row, by its number. The rows are read from a folder of whoever measures.
"""

import csv
import random
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import astuple, dataclass, fields, replace
from pathlib import Path

import duckdb
from colombia_medicines_catalog.sql import quote_text

from colombia_medicines_normalizer import baselines, ingredients
from colombia_medicines_normalizer.evaluation import (
    SAMPLES,
    SEED,
    Method,
    Same,
    Tally,
    score,
    whole,
)
from colombia_medicines_normalizer.evaluation import _number as as_number
from colombia_medicines_normalizer.normalizer import (
    WRITTEN,
    Component,
    Lists,
    Normalized,
    Normalizer,
)

DEFAULT_DIR = Path(__file__).parent / "data" / "external"
READINGS = "readings.csv"
SALES = "sales.csv"
REREADINGS = "each_unit.csv"
# The files of whoever measures: the rows of the lists and what each one says.
ROWS = "rows.csv"
LABELS = "labels.csv"
COMPONENTS = "label_components.csv"
NEEDED = (ROWS, LABELS, COMPONENTS)

LISTS = {
    "vital": "unavailable vital medicines",
    "otc": "without a prescription",
}
# The two lists that the correction of "/1U" was read with.
REREAD = {
    "vital": "unavailable vital medicines, already read",
    "excluded": "taken out of that list, never read before",
}
FIELDS = ("substances", "strengths", "form")
METHODS = {
    "normalizer": "the normalizer",
    "other_order": "  with the form before the strength",
    "simple_rules": "simple rules",
}
# What a CUM needs to be covered: its ingredients, its strengths and its form.
ALL = "isf"
IN_FORCE = frozenset({"i7cb-raxc", "vgr4-gemg"})
STATES = {
    "in_force": "in force",
    "not_in_force": "not in force any more",
    "not_in_release": "not in the release",
}
MEASURES = ("units", "value", "CUM")
RELEASE_TABLES = ("registros", "presentaciones", "composicion")


class ExternalError(Exception):
    """A file to measure with is missing or says something impossible."""


# The lists of INVIMA ------------------------------------------------------------------


@dataclass(frozen=True)
class Reading:
    """The counts of a row of a list.

    Each method has, for each datum, the items given, the ones of the label and the
    right ones. A datum with a reason in `..._out` was set aside before measuring.
    `combination` is the same number in the rows with the same substances, `unlisted`
    how many of them the package does not have, and `odd` is "yes" when what the list
    says can be read but looks wrong.
    """

    list: str
    row: int
    combination: int
    unlisted: int
    odd: str
    substances_out: str
    strengths_out: str
    form_out: str
    normalizer: str
    other_order: str
    simple_rules: str

    def out(self, field: str) -> str:
        return str(getattr(self, f"{field}_out"))

    def counts(self, method: str, field: str) -> tuple[int, int, int]:
        given, label, right = (
            str(getattr(self, method)).split()[FIELDS.index(field)].split("/")
        )
        return int(given), int(label), int(right)


@dataclass(frozen=True)
class Row:
    """A row of a list with its label.

    `names` has, for each substance, the keys that are right. `strengths` goes with
    `names`, and is empty for an amount set aside.
    """

    list: str
    number: int
    texts: Mapping[str, str]
    names: tuple[tuple[str, ...], ...]
    strengths: tuple[Component, ...]
    forms: tuple[str, ...]
    out: Mapping[str, str]
    unlisted: int
    odd: bool


def rows(folder: Path) -> list[Row]:
    """The rows of the two lists, from the files of whoever measures."""
    missing = [name for name in NEEDED if not (folder / name).is_file()]
    if missing:
        raise ExternalError(f"{folder} has no {', '.join(missing)}")
    same = Same()
    labels = {(row["list"], row["row"]): row for row in _read(folder / LABELS)}
    parts: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for part in _read(folder / COMPONENTS):
        parts[part["list"], part["row"]].append(part)
    found = []
    for row in _read(folder / ROWS):
        id = row["list"], row["row"]
        label = labels[id]
        named = [part["name"].split("|") for part in parts[id] if part["name"]]
        found.append(
            Row(
                list=row["list"],
                number=int(row["row"]),
                texts={
                    "normalizer": _joined(row, "substances", "strength", "form"),
                    "other_order": _joined(row, "substances", "form", "strength"),
                },
                names=tuple(
                    tuple(same.key(name.lstrip("~")) for name in names)
                    for names in named
                ),
                strengths=tuple(
                    Component(
                        amount=part["amount"],
                        unit=part["unit"],
                        per_amount=part["per_amount"],
                        per_unit=part["per_unit"],
                    )
                    for part in parts[id]
                ),
                forms=tuple(filter(None, label["form"].split("|"))),
                out={field: label[f"{field}_out"] for field in FIELDS},
                unlisted=sum(all(name[0] == "~" for name in names) for names in named),
                odd=label["odd"] == "yes",
            )
        )
    return found


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def _joined(row: Mapping[str, str], *columns: str) -> str:
    return " ".join(filter(None, (row[column] for column in columns)))


def _items(
    parts: Iterable[tuple[str, Component]], *, several: bool
) -> tuple[Counter[tuple[str, ...]], Counter[tuple[str, ...]]]:
    """The substances and the strengths. With `several`, a strength has its owner."""
    substances: Counter[tuple[str, ...]] = Counter()
    strengths: Counter[tuple[str, ...]] = Counter()
    for name, part in parts:
        if name:
            substances[(name,)] = 1
        per = (as_number(part.per_amount), part.per_unit)
        for amount, unit in (
            (part.amount, part.unit),
            (part.reference_amount, part.reference_unit),
        ):
            if amount:
                owner = name if several else ""
                strengths[(owner, as_number(amount), unit, *per)] += 1
    return substances, strengths


def compare(
    row: Row, read: Normalized, same: Same
) -> dict[str, tuple[Counter[tuple[str, ...]], ...]]:
    """What a method gives of a row and what its label has, for each datum."""
    # Two names that are right for one substance count as one name.
    first = {name: names[0] for names in row.names for name in names}
    given = []
    for part in read.components:
        name = part.ingredient or part.name
        key = same.key(name) if name and part.found == WRITTEN else ""
        given.append((first.get(key, key), part))
    names = [names[0] for names in row.names] or [""] * len(row.strengths)
    several = len(set(names)) > 1
    substances, strengths = _items(given, several=several)
    mine, theirs = _items(zip(names, row.strengths, strict=True), several=several)
    form = row.forms[0] if read.form in row.forms else read.form
    return {
        "substances": (substances, mine),
        "strengths": (strengths, theirs),
        "form": (
            Counter([(form,)] if form else []),
            Counter([(row.forms[0],)] if row.forms else []),
        ),
    }


def read_lists(
    folder: Path, details: Path | None = None, lists: Lists | None = None
) -> list[Reading]:
    """Reads each row with each method. `details` gets every datum that is not right."""
    lists = lists or Lists.load()
    main = Normalizer(lists).normalize
    methods: dict[str, tuple[Method, str]] = {
        "normalizer": (main, "normalizer"),
        "other_order": (main, "other_order"),
        "simple_rules": (baselines.SimpleRules(lists), "normalizer"),
    }
    same = Same()
    combinations: dict[tuple[str, tuple[tuple[str, ...], ...]], int] = {}
    readings, wrong = [], []
    for row in rows(folder):
        counts = {}
        for method, (read, order) in methods.items():
            found = compare(row, read(row.texts[order]), same)
            said = []
            for field, (one, other) in found.items():
                total = one.total(), other.total(), (one & other).total()
                said.append("0/0/0" if row.out[field] else "/".join(map(str, total)))
                if not row.out[field] and one != other:
                    extra, less = _say(one - other), _say(other - one)
                    wrong.append(
                        (
                            row.list,
                            row.number,
                            method,
                            field,
                            extra,
                            less,
                            row.texts[order],
                        )
                    )
            counts[method] = " ".join(said)
        key = row.list, tuple(sorted(row.names)) or ((str(row.number),),)
        readings.append(
            Reading(
                row.list,
                row.number,
                combinations.setdefault(key, len(combinations) + 1),
                row.unlisted,
                "yes" if row.odd else "no",
                row.out["substances"],
                row.out["strengths"],
                row.out["form"],
                **counts,
            )
        )
    if details:
        columns = ("list", "row", "method", "field", "extra", "missed", "text")
        _write(details, columns, wrong)
    return readings


def _say(items: Counter[tuple[str, ...]]) -> str:
    return "; ".join(" ".join(filter(None, item)) for item in items.elements())


def _write(
    path: Path, columns: Iterable[str], lines: Iterable[Iterable[object]]
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        rows = csv.writer(file, lineterminator="\n")
        rows.writerow(columns)
        rows.writerows(lines)


def write_readings(readings: Sequence[Reading], folder: Path = DEFAULT_DIR) -> None:
    columns = (field.name for field in fields(Reading))
    _write(folder / READINGS, columns, map(astuple, readings))


def readings(folder: Path = DEFAULT_DIR) -> list[Reading]:
    """The counts of each row, as they were measured."""
    whole_numbers = ("row", "combination", "unlisted")
    return [
        Reading(**{**row, **{name: int(row[name]) for name in whole_numbers}})  # type: ignore[arg-type]
        for row in _read(folder / READINGS)
    ]


def tallies(found: Iterable[Reading], method: str) -> list[Tally]:
    """The counts of a method, without what was set aside."""
    return [
        Tally(str(row.row), row.list, field, *row.counts(method, field), "", "")
        for row in found
        for field in FIELDS
        if not row.out(field)
    ]


def clear(found: Iterable[Reading]) -> list[Reading]:
    """The rows with nothing set aside."""
    return [row for row in found if not any(row.out(field) for field in FIELDS)]


def by_combination(found: Iterable[Reading], method: str) -> tuple[float, float, float]:
    """The part of the rows with everything right, each combination counted once.

    With its interval of 95%, from samples of the combinations.
    """
    shares: dict[int, list[bool]] = defaultdict(list)
    for row in clear(found):
        counts = [row.counts(method, field) for field in FIELDS]
        shares[row.combination].append(all(a == b == c for a, b, c in counts))
    values = [sum(each) / len(each) for each in shares.values()]
    pick = random.Random(SEED)
    means = sorted(
        sum(pick.choices(values, k=len(values))) / len(values) for _ in range(SAMPLES)
    )
    middle = sum(values) / len(values)
    return middle, means[SAMPLES // 40], means[-SAMPLES // 40]


# The sales of SISMED ------------------------------------------------------------------


@dataclass(frozen=True)
class Sold:
    """What was sold of a CUM and what the package says of it.

    `columns`, `name` and `simple_rules` have a letter for each datum that they give:
    `i` the ingredients, `s` the strengths and `f` the form. `agrees` is "yes" when the
    ingredients read in the name are the ones that the CUM registers.
    """

    expediente: str
    consecutivo: str
    units: float
    value: float
    state: str
    columns: str
    name: str
    agrees: str
    simple_rules: str


# The correction of "/1U" -------------------------------------------------------------


@dataclass(frozen=True)
class Rereading:
    """The strengths of a row before and after reading "/1U" as each unit.

    `each_unit` is "yes" when the text has it. `before` and `after` have the strengths
    given, the ones of the label and the right ones, as 2/1/1, and `out` why they were
    set aside. `all_before` and `all_after` say whether everything of the row is right,
    and are empty when something was set aside or has no label.
    """

    list: str
    row: int
    each_unit: str
    out: str
    before: str
    after: str
    all_before: str
    all_after: str


FILES: dict[str, type] = {READINGS: Reading, SALES: Sold, REREADINGS: Rereading}


def rereadings(folder: Path = DEFAULT_DIR) -> list[Rereading]:
    """The strengths of each row with the rule before and after, as they were read."""
    return [
        Rereading(**{**row, "row": int(row["row"])})  # type: ignore[arg-type]
        for row in _read(folder / REREADINGS)
    ]


def rereading_report(found: Sequence[Rereading]) -> str:
    """What the correction of "/1U" changed in the strengths, as text."""
    lines = [f"{'Strengths':32}given label right  {'precision':20}recall"]
    for kind, title in REREAD.items():
        rows = [row for row in found if row.list == kind]
        clear = [row for row in rows if not row.out]
        with_it = [row for row in clear if row.each_unit == "yes"]
        lines.append(f"{title} ({len(rows)})")
        for when in ("before", "after"):
            counted = [
                Tally(str(row.row), kind, "strengths", *_counts(row, when), "", "")
                for row in clear
            ]
            one = score(counted, kind, "strengths")
            lines.append(
                f"  {when:30}{one.given:5}{one.label:6}{one.right:6}  "
                f"{one.precision!s:20}{one.recall}"
            )
        lines.append(_change(f'rows with "/1U" right, of {len(with_it)}', with_it))
        lines.append(
            _change(f"rows with their strengths right, of {len(clear)}", clear)
        )
        if whole_rows := [row for row in clear if row.all_before]:
            before, after = (
                sum(getattr(row, f"all_{when}") == "yes" for row in whole_rows)
                for when in ("before", "after")
            )
            title = f"everything right, of {len(whole_rows)}"
            lines.append(f"  {title:41}{before:6} before, {after} after")
    return "\n".join(lines)


def _counts(row: Rereading, when: str) -> tuple[int, int, int]:
    given, label, right = str(getattr(row, when)).split("/")
    return int(given), int(label), int(right)


def _change(title: str, rows: Sequence[Rereading]) -> str:
    before, after = (
        sum(len(set(_counts(row, when))) == 1 for row in rows)
        for when in ("before", "after")
    )
    return f"  {title:41}{before:6} before, {after} after"


@dataclass(frozen=True)
class _Product:
    state: str
    name: str
    parts: tuple[tuple[str, str, str], ...]
    form: str


def _products(release: Path) -> dict[tuple[str, str], _Product]:
    """Each CUM of the release: its name, its composition and its form."""
    missing = [
        name for name in RELEASE_TABLES if not (release / f"{name}.parquet").is_file()
    ]
    if missing:
        raise ExternalError(f"the release in {release} has no {', '.join(missing)}")
    path = {
        name: quote_text((release / f"{name}.parquet").as_posix())
        for name in RELEASE_TABLES
    }
    with duckdb.connect() as connection:
        found = connection.execute(
            "WITH c AS (SELECT source_dataset, expediente, consecutivocum, "
            "list_sort(list([coalesce(principioactivo, ''), coalesce(cantidad, ''), "
            "coalesce(unidadmedida, '')])) AS parts "
            f"FROM read_parquet({path['composicion']}) GROUP BY ALL) "
            "SELECT expediente, consecutivocum, source_dataset, producto, parts, "
            f"formafarmaceutica FROM read_parquet({path['presentaciones']}) AS p "
            "LEFT JOIN c USING (source_dataset, expediente, consecutivocum) "
            f"LEFT JOIN read_parquet({path['registros']}) AS r "
            "USING (source_dataset, expediente)"
        ).fetchall()
    return {
        (str(number), str(pack)): _Product(
            "in_force" if table in IN_FORCE else "not_in_force",
            str(name or ""),
            tuple((str(a), str(b), str(c)) for a, b, c in parts or ()),
            str(form or ""),
        )
        for number, pack, table, name, parts, form in found
    }


def _by_columns(product: _Product, known: baselines.Known) -> str:
    parts = [known.component(*part, "") for part in product.parts]
    return _letters(
        bool(parts) and all(part.ingredient for part in parts),
        bool(parts) and all(part.amount and part.unit for part in parts),
        bool(known.form(product.form)),
    )


def _by_name(read: Normalized) -> str:
    amounts = [part for part in read.components if part.amount or part.reference_amount]
    return _letters(
        any(part.found for part in read.components),
        bool(amounts)
        and "strength" not in read.missing
        and all(part.unit or part.reference_unit for part in amounts),
        bool(read.form),
    )


def _letters(ingredient: bool, strength: bool, form: bool) -> str:
    said = (ingredient, strength, form)
    return "".join(letter for letter, there in zip(ALL, said, strict=True) if there)


def weigh_sales(sales: Path, release: Path, lists: Lists | None = None) -> list[Sold]:
    """What the package says of each CUM sold.

    `sales` is a CSV file with `expediente`, `consecutivo`, `units` and `value`.
    """
    lists = lists or Lists.load()
    products = _products(release)
    known = baselines.Known.load()
    current = ingredients.current(ingredients.read()[0])
    read = Normalizer(lists).normalize
    simple = baselines.SimpleRules(lists)
    sold = []
    for row in _read(sales):
        id = row["expediente"], row["consecutivo"]
        amounts = float(row["units"]), float(row["value"])
        product = products.get(id)
        if product is None:
            sold.append(Sold(*id, *amounts, "not_in_release", "", "", "no", ""))
            continue
        said = read(product.name)
        registered = {known.texts.get(text, "") for text, _, _ in product.parts}
        given = {
            current.get(part.ingredient, part.ingredient) for part in said.components
        }
        sold.append(
            Sold(
                *id,
                *amounts,
                product.state,
                _by_columns(product, known),
                _by_name(said),
                "yes" if given - {""} == registered else "no",
                _by_name(simple(product.name)),
            )
        )
    return sold


def write_sales(sold: Sequence[Sold], folder: Path = DEFAULT_DIR) -> None:
    lines = (
        (*astuple(row)[:2], _plain(row.units), f"{row.value:.0f}", *astuple(row)[4:])
        for row in sold
    )
    _write(folder / SALES, (field.name for field in fields(Sold)), lines)


def _plain(units: float) -> str:
    return f"{units:.3f}".rstrip("0").rstrip(".")


def sales(folder: Path = DEFAULT_DIR) -> list[Sold]:
    """What was sold of each CUM, as it was counted."""
    return [
        Sold(**{**row, "units": float(row["units"]), "value": float(row["value"])})  # type: ignore[arg-type]
        for row in _read(folder / SALES)
    ]


def covered(rows: Sequence[Sold], column: str, letters: str) -> list[float]:
    """The part of the units, of the value and of the CUM that has some data."""
    has = [set(letters) <= set(str(getattr(row, column))) for row in rows]
    parts = []
    for weights in (
        [row.units for row in rows],
        [row.value for row in rows],
        [1.0] * len(rows),
    ):
        some = sum(weight for weight, there in zip(weights, has, strict=True) if there)
        parts.append(some / sum(weights) if sum(weights) else 0.0)
    return parts


def coverage_interval(rows: Iterable[Sold], column: str) -> tuple[float, float]:
    """The interval of the units covered, from samples of the registrations."""
    totals: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    for row in rows:
        covered = set(ALL) <= set(str(getattr(row, column)))
        totals[row.expediente][0] += row.units * covered
        totals[row.expediente][1] += row.units
    values = list(totals.values())
    pick = random.Random(SEED)
    shares = []
    for _ in range(SAMPLES):
        some, every = map(sum, zip(*pick.choices(values, k=len(values)), strict=True))
        shares.append(some / every)
    shares.sort()
    return shares[SAMPLES // 40], shares[-SAMPLES // 40]


# The reports --------------------------------------------------------------------------


def lists_report(found: Sequence[Reading]) -> str:
    """The counts of the two lists, as text."""
    lines = [f"{'':32}given label right  {'precision':20}{'recall':20}F1"]
    for kind, title in LISTS.items():
        rows = [row for row in found if row.list == kind]
        counted = tallies(rows, "normalizer")
        lines.append(f"{title} ({len(rows)})")
        for field in FIELDS:
            one = score(counted, kind, field)
            low, high = one.f1_interval
            lines.append(
                f"  {field:30}{one.given:5}{one.label:6}{one.right:6}  "
                f"{one.precision!s:20}{one.recall!s:20}"
                f"{one.f1:.2f} ({low:.2f} to {high:.2f})"
            )
        lines += _whole_lines(rows, kind)
    lines += ["", *_methods(found), "", *_set_aside(found)]
    return "\n".join(line.rstrip() for line in lines)


def _whole_lines(rows: Sequence[Reading], kind: str) -> list[str]:
    right = whole(tallies(clear(rows), "normalizer"), kind)
    middle, low, high = by_combination(rows, "normalizer")
    return [
        f"  {f'everything right, of {right.total}':30}{right.count:17}  {right}",
        f"  {'each combination once':49}{middle:.2f} ({low:.2f} to {high:.2f})",
    ]


def _methods(found: Sequence[Reading]) -> list[str]:
    columns = "".join(f"{field:12}" for field in (*FIELDS, "all right"))
    lines = [f"{'F1':36}{columns}"]
    for kind, title in LISTS.items():
        rows = [row for row in found if row.list == kind]
        lines.append(title)
        for method, name in METHODS.items():
            counted = tallies(rows, method)
            values = [score(counted, kind, field).f1 for field in FIELDS]
            values.append(whole(tallies(clear(rows), method), kind).value)
            lines.append(
                f"  {name:34}" + "".join(f"{value:<12.2f}" for value in values)
            )
    return lines


def _set_aside(found: Sequence[Reading]) -> list[str]:
    lines = [f"{'Set aside before measuring':44}{'vital':>6}{'otc':>6}"]
    counts = Counter(
        (field, row.out(field), row.list)
        for row in found
        for field in FIELDS
        if row.out(field)
    )
    for field in FIELDS:
        reasons = sorted({reason for one, reason, _ in counts if one == field})
        for reason in reasons:
            numbers = "".join(f"{counts[field, reason, kind]:6}" for kind in LISTS)
            lines.append(f"  {f'{field}: {reason}':42}{numbers}")
    return lines


def sales_report(sold: Sequence[Sold]) -> str:
    """How much of what is sold is covered, as text."""
    lines = [_heads("Sales with the data normalized", *MEASURES)]
    for column, title in (
        ("columns", "by the columns of the CUM"),
        ("name", "by the name alone"),
        ("simple_rules", "by the name alone, with the simple rules"),
    ):
        lines.append(title)
        for letters, name in (
            ("i", "ingredient"),
            ("s", "strength"),
            ("f", "form"),
            (ALL, "the three"),
        ):
            lines.append(_shares(name, covered(sold, column, letters)))
        low, high = coverage_interval(sold, column)
        lines.append(f"  {'interval of the three':40}{low:7.1%} to {high:.1%}")
    lines += [
        "",
        _heads("Of the names that give an ingredient", *MEASURES),
        _shares(
            "exactly the ingredients of the CUM",
            _agreeing([row for row in sold if "i" in row.name]),
        ),
        "",
        _heads("By the columns, the three", *MEASURES, "sold"),
    ]
    total = sum(row.units for row in sold)
    for state, title in STATES.items():
        rows = [row for row in sold if row.state == state]
        part = sum(row.units for row in rows) / total
        lines.append(_shares(title, covered(rows, "columns", ALL)) + f"{part:8.1%}")
    return "\n".join(lines)


def _heads(title: str, *columns: str) -> str:
    return f"{title:42}" + "".join(f"{column:>8}" for column in columns)


def _shares(name: str, parts: Sequence[float]) -> str:
    return f"  {name:40}" + "".join(f"{part:8.1%}" for part in parts)


def _agreeing(rows: Sequence[Sold]) -> list[float]:
    marked = [replace(row, columns=ALL * (row.agrees == "yes")) for row in rows]
    return covered(marked, "columns", ALL)

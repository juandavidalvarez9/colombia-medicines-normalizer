"""Measures how often the normalizer is right.

`docs/evaluation.md` says how, and was written before the rules. `measure` compares what
a method reads with 300 labels, and `against_the_cum` with the fields of the CUM of
the registrations held out, which are not labels of the text.

There are two sets of 300. The first one measured the version before and then showed its
errors, so the second one is the one that measures this version.
"""

import csv
import random
import re
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import astuple, dataclass, fields
from decimal import Decimal, InvalidOperation
from pathlib import Path

from colombia_medicines_normalizer import (
    baselines,
    form_rules,
    forms,
    ingredients,
    labelling,
    sources,
)
from colombia_medicines_normalizer.ingredient_rules import plain, squash
from colombia_medicines_normalizer.normalizer import (
    WRITTEN,
    Component,
    Lists,
    Normalized,
    Normalizer,
)

Method = Callable[[str], Normalized]
Item = tuple[str, ...]

GROUPS = {"product": "names of products", "composition": "raw materials"}
FIELDS = {
    "product": ("substances", "strengths", "form"),
    "composition": ("substances", "strengths"),
}
# The precision to reach in the names of products, and how many get an ingredient.
GOALS = {"substances": 0.90, "strengths": 0.95, "form": 0.95}
COVERAGE = 0.90
SAMPLES = 2000
SEED = 20261230
Z = 1.959964


# What a description says, as items ----------------------------------------------------


def _loose(name: str) -> tuple[str, ...]:
    """The words of a name without "de", their order nor the last vowel of each one."""
    words = plain(name).replace("-", " ").split()
    return tuple(
        sorted(re.sub(r"[AEIOU]$", "", word) for word in words if word != "DE")
    )


class Same:
    """When two names are the same substance: one id of the list or the same words.

    The words can differ in "de", in their order and in the last vowel of each one, as
    in norfloxacino and norfloxacina, when that leads to one ingredient only.
    """

    def __init__(self) -> None:
        listed, variants, _ = ingredients.read()
        self._current = ingredients.current(listed)
        self._ids = {row.id for row in listed}
        self._names = {squash(row.name): row.id for row in listed}
        self._names |= {squash(row.id): row.id for row in listed}
        self._texts = {row.text: row.ingredient for row in variants}
        self._loose: dict[tuple[str, ...], set[str]] = {}
        for row in listed:
            for name in (row.name, row.id):
                current = self._current.get(row.id, row.id)
                self._loose.setdefault(_loose(name), set()).add(current)

    def key(self, name: str) -> str:
        id = name if name in self._ids else self._names.get(squash(name), "")
        if id:
            return self._current.get(id, id)
        near = self._loose.get(_loose(name), set())
        if len(near) == 1:
            return next(iter(near))
        return " ".join(sorted(plain(name).split()) if near else _loose(name))

    def registered(self, joined: str) -> frozenset[str]:
        """The ids of the ingredients that the CUM registers for a product."""
        ids = (self._texts.get(text, "") for text in sources.split_texts(joined))
        return frozenset(self._current.get(id, id) for id in ids if id)


def _number(text: str) -> str:
    try:
        return str(Decimal(text).normalize()) if text else ""
    except InvalidOperation:
        return text


@dataclass(frozen=True)
class Case:
    """A labelled description with its items: what a method has to give."""

    description: labelling.Description
    label: labelling.Label
    items: Mapping[str, Counter[Item]]
    several: bool


def cases(folder: Path = labelling.SECOND_DIR) -> list[Case]:
    """The labelled descriptions, in their order.

    When no form of the list was close, a label has the words of the text. If they are
    now the name of a form, such as "gotas", they are that form.
    """
    same = Same()
    named = {plain(form.name): form.id for form in forms.read()[0]}
    labels = {row.id: row for row in labelling.read(labelling.LABELS, folder)}
    parts: dict[str, list[labelling.Component]] = {}
    for row in labelling.read(labelling.COMPONENTS, folder):
        parts.setdefault(row.id, []).append(row)
    made = []
    for each in labelling.read(labelling.DESCRIPTIONS, folder):
        label = labels[each.id]
        components = [
            (same.key(row.name) if row.name else "", row)
            for row in parts.get(each.id, [])
        ]
        several = len({name for name, _ in components if name}) > 1
        items = _items(components, each.group, several=several)
        words = label.other_form
        form = label.form or named.get(plain(words), words)
        items["form"] = Counter([(form,)] if form else [])
        made.append(Case(each, label, items, several))
    return made


def _items(
    components: Iterable[tuple[str, Component | labelling.Component]],
    group: str,
    *,
    several: bool,
) -> dict[str, Counter[Item]]:
    """The substances and the strengths. With `several`, a strength has its owner."""
    substances: Counter[Item] = Counter()
    strengths: Counter[Item] = Counter()
    for name, row in components:
        if name:
            substances[(name,)] = 1
        owner = name if several else ""
        if group == "composition":
            if row.amount:
                strengths[(owner, "before", _number(row.amount), row.unit)] += 1
            if row.reference_amount:
                number = _number(row.reference_amount)
                strengths[(owner, "after", number, row.reference_unit)] += 1
        elif row.amount:
            per = (_number(row.per_amount), row.per_unit)
            strengths[(owner, _number(row.amount), row.unit, *per)] += 1
    return {"substances": substances, "strengths": strengths}


def _given(read: Normalized, case: Case, same: Same) -> dict[str, Counter[Item]]:
    components = [
        (
            same.key(row.ingredient or row.name)
            if row.found == WRITTEN and (row.ingredient or row.name)
            else "",
            row,
        )
        for row in read.components
    ]
    items = _items(components, case.description.group, several=case.several)
    items["form"] = Counter([(read.form,)] if read.form else [])
    return items


# Counting -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Tally:
    """One field of one description: the items given, in the label and right."""

    id: str
    group: str
    field: str
    given: int
    label: int
    right: int
    wrong_items: str
    missed_items: str


def measure(method: Method, described: Sequence[Case]) -> list[Tally]:
    """What a method gives for each field of each description."""
    same = Same()
    found = []
    for case in described:
        given = _given(method(case.description.text), case, same)
        for field in FIELDS[case.description.group]:
            one, other = given[field], case.items[field]
            found.append(
                Tally(
                    case.description.id,
                    case.description.group,
                    field,
                    one.total(),
                    other.total(),
                    (one & other).total(),
                    _say(one - other),
                    _say(other - one),
                )
            )
    return found


def _say(items: Counter[Item]) -> str:
    return "; ".join(" ".join(filter(None, item)) for item in items.elements())


@dataclass(frozen=True)
class Part:
    """A part of a total, with its interval of 95% by Wilson's formula."""

    count: int
    total: int

    @property
    def value(self) -> float:
        return self.count / self.total if self.total else 0.0

    @property
    def interval(self) -> tuple[float, float]:
        if not self.total:
            return 0.0, 1.0
        n, p = self.total, self.value
        below = 1 + Z**2 / n
        middle = (p + Z**2 / (2 * n)) / below
        half = Z * (p * (1 - p) / n + Z**2 / (4 * n**2)) ** 0.5 / below
        return max(0.0, middle - half), min(1.0, middle + half)

    def __str__(self) -> str:
        low, high = self.interval
        return f"{self.value:.2f} ({low:.2f} to {high:.2f})"


@dataclass(frozen=True)
class Score:
    """Precision, recall and F1 of a field."""

    given: int
    label: int
    right: int
    f1_interval: tuple[float, float]

    @property
    def precision(self) -> Part:
        return Part(self.right, self.given)

    @property
    def recall(self) -> Part:
        return Part(self.right, self.label)

    @property
    def f1(self) -> float:
        return _f1(self.given, self.label, self.right)


def _f1(given: int, label: int, right: int) -> float:
    return 2 * right / (given + label) if given + label else 0.0


def score(tallies: Iterable[Tally], group: str, field: str) -> Score:
    """The score of a field of a group, with the interval of its F1 by resampling."""
    rows = [
        (row.given, row.label, row.right)
        for row in tallies
        if row.group == group and row.field == field
    ]
    pick = random.Random(SEED)
    values = []
    for _ in range(SAMPLES if rows else 0):
        sample = pick.choices(rows, k=len(rows))
        values.append(_f1(*(sum(column) for column in zip(*sample, strict=True))))
    values.sort()
    interval = (
        (values[len(values) // 40], values[-len(values) // 40]) if rows else (0, 1)
    )
    given, label, right = (sum(row[at] for row in rows) for at in range(3))
    return Score(given, label, right, interval)


def whole(tallies: Iterable[Tally], group: str) -> Part:
    """The descriptions with every field right, with nothing missing or added."""
    right: dict[str, bool] = {}
    for row in tallies:
        if row.group == group:
            fine = row.given == row.label == row.right
            right[row.id] = right.get(row.id, True) and fine
    return Part(sum(right.values()), len(right))


def empty(tallies: Iterable[Tally], group: str, field: str) -> tuple[Part, Part]:
    """The descriptions with a field empty: in what is given and in the label."""
    rows = [row for row in tallies if row.group == group and row.field == field]
    return (
        Part(sum(not row.given for row in rows), len(rows)),
        Part(sum(not row.label for row in rows), len(rows)),
    )


def write_details(tallies: Iterable[Tally], path: Path) -> None:
    """Every field of every description, to look at the errors."""
    with path.open("w", encoding="utf-8", newline="") as file:
        rows = csv.writer(file, lineterminator="\n")
        rows.writerow(field.name for field in fields(Tally))
        rows.writerows(map(astuple, tallies))


# Against what the CUM registers -------------------------------------------------------


@dataclass(frozen=True)
class Registry:
    """What the normalizer gives next to what the CUM registers for the same product.

    `ingredients` compares all of them, written or through the brand. The other two
    count the names where both sides have the field, by how the two go together.
    """

    names: int
    ingredients: Score
    written: Part
    exact: Part
    no_ingredient: Part
    strengths: Mapping[str, int]
    forms: Mapping[str, int]


def through_the_brand(method: Method, described: Iterable[Case]) -> Registry:
    """The names of the labelled set against the ingredients that the CUM registers."""
    same = Same()
    return _registry(
        (
            method(case.description.text),
            same.registered(case.label.registered),
            (),
            "",
        )
        for case in described
        if case.description.group == "product"
    )


def against_the_cum(method: Method, rows: Iterable[baselines.Registered]) -> Registry:
    """Names of products against all the fields that the CUM has of them."""
    return _registry(
        (
            method(row.text),
            frozenset(part.ingredient for part in row.components if part.ingredient),
            row.components,
            row.form,
        )
        for row in rows
    )


def _registry(
    rows: Iterable[tuple[Normalized, frozenset[str], Sequence[Component], str]],
) -> Registry:
    said = form_rules.Reader(forms.read()[0])
    tallies = []
    strengths: Counter[str] = Counter()
    kinds: Counter[str] = Counter()
    written = written_right = 0
    for number, (read, registered, parts, form) in enumerate(rows):
        given = {row.ingredient for row in read.components if row.ingredient}
        direct = {
            row.ingredient
            for row in read.components
            if row.ingredient and row.found == WRITTEN
        }
        written += len(direct)
        written_right += len(direct & registered)
        tallies.append(
            Tally(
                str(number),
                "product",
                "ingredients",
                len(given),
                len(registered),
                len(given & registered),
                "",
                "",
            )
        )
        with_amount = [part for part in parts if part.amount and part.unit]
        amounts = [row for row in read.components if row.amount and row.unit]
        if with_amount and amounts:
            strengths[_worst(amounts, with_amount)] += 1
        if form and read.form:
            kinds[said.compare(read.form, form)] += 1
        elif form:
            kinds["empty"] += 1
    exact = sum(row.given == row.label == row.right for row in tallies)
    none = sum(not row.given for row in tallies)
    return Registry(
        len(tallies),
        score(tallies, "product", "ingredients"),
        Part(written_right, written),
        Part(exact, len(tallies)),
        Part(none, len(tallies)),
        strengths,
        kinds,
    )


def _worst(amounts: Sequence[Component], parts: Sequence[Component]) -> str:
    """How the amounts of a name go with the ones of the CUM: as the worst of them."""
    order = ("same", "other unit or volume", "different")
    return max(
        (
            min((_alike(each, part) for part in parts), key=order.index)
            for each in amounts
        ),
        key=order.index,
    )


def _alike(one: Component, other: Component) -> str:
    if _number(one.amount) == _number(other.amount) and one.unit == other.unit:
        return "same"
    mine, theirs = _sizes(one), _sizes(other)
    for kind in mine.keys() & theirs.keys():
        if abs(mine[kind] - theirs[kind]) <= 0.01 * max(mine[kind], theirs[kind]):
            return "other unit or volume"
    return "different"


def _sizes(row: Component) -> dict[str, float]:
    """An amount in mg or units, in all and in each mL or g."""
    amount = re.sub(r"[^\d.]", "", row.amount.replace(",", "."))
    try:
        number = float(amount)
    except ValueError:
        return {}
    if row.unit == "%":
        return {"mg each": number * 10}
    if row.unit == "mg/mL":
        return {"mg each": number}
    factor, kind = {
        "mg": (1.0, "mg"),
        "g": (1000.0, "mg"),
        "ug": (0.001, "mg"),
        "[iU]": (1.0, "[iU]"),
        "10*6.[iU]": (1e6, "[iU]"),
    }.get(row.unit, (1.0, row.unit))
    sizes = {kind: number * factor}
    if row.per_unit in ("mL", "g") and float(row.per_amount or 0):
        sizes[f"{kind} each"] = number * factor / float(row.per_amount)
    return sizes


# The report ---------------------------------------------------------------------------


def report(
    release: Path | None = None,
    details: Path | None = None,
    folder: Path = labelling.SECOND_DIR,
) -> str:
    """The whole measure, as text."""
    described = cases(folder)
    lists = Lists.load(held_out=False)
    method = Normalizer(lists).normalize
    main = measure(method, described)
    every = Normalizer(Lists.load()).normalize
    if details:
        write_details(main, details)
    doubtful = {case.description.id for case in described if case.label.doubt == "yes"}
    known = {
        case.description.id for case in described if case.description.known == "yes"
    }
    rows: list[tuple[str, list[Tally]]] = [
        ("the normalizer", main),
        (
            "  with the whole lists",
            measure(every, described),
        ),
        (
            f"  without the {len(doubtful)} doubtful labels",
            [row for row in main if row.id not in doubtful],
        ),
        (
            f"  without the {len(known)} known names",
            [row for row in main if row.id not in known],
        ),
        ("simple rules", measure(baselines.SimpleRules(lists), described)),
    ]
    registered = None
    if release:
        names = baselines.products(release)
        raw = baselines.raw_materials(release)
        rows += [
            ("same name in the CUM", measure(baselines.SameName(names), described)),
            (
                "most similar name",
                measure(baselines.MostSimilar(names, raw), described),
            ),
        ]
        texts = labelled_texts()
        registered = against_the_cum(method, baselines.without(names, texts))
    through, whole_lists = (
        through_the_brand(method, described),
        through_the_brand(every, described),
    )
    lines = [*_fields(main), "", *_goals(main, whole_lists), ""]
    lines += [*_compared(rows), "", *_empties(main), ""]
    lines += [
        "All the ingredients of the names, next to the ones that the CUM registers"
    ]
    lines += _said(through)
    lines += ["  With the whole lists, which were made with these products too"]
    lines += _said(whole_lists)[1:]
    if registered:
        lines += ["", "The names held out, next to the fields of the CUM"]
        lines += _said(registered)
    return "\n".join(line.rstrip() for line in lines)


def labelled_texts() -> set[str]:
    """The texts of the two sets of labelled descriptions, in plain capitals."""
    return {
        plain(row.text)
        for folder, _ in labelling.SETS.values()
        for row in labelling.read(labelling.DESCRIPTIONS, folder)
    }


def _goals(tallies: Sequence[Tally], whole_lists: Registry) -> list[str]:
    """Whether each goal is reached, by its value and not by its interval."""
    lines = [f"{'The goals for the names of products':40}goal  value"]
    for field, goal in GOALS.items():
        found = score(tallies, "product", field).precision
        lines.append(_goal(f"{field}, precision", goal, found))
    none = whole_lists.no_ingredient
    some = Part(none.total - none.count, none.total)
    return [*lines, _goal("with an ingredient, whole lists", COVERAGE, some)]


def _goal(name: str, goal: float, found: Part) -> str:
    reached = "reached" if found.value >= goal else "not reached"
    return f"  {name:38}{goal:.2f}  {found.value:.3f}  {reached}"


def _fields(tallies: Sequence[Tally]) -> list[str]:
    lines = [f"{'':32}given label right  {'precision':20}{'recall':20}F1"]
    for group, title in GROUPS.items():
        part = whole(tallies, group)
        lines.append(f"{title} ({part.total})")
        for field in FIELDS[group]:
            one = score(tallies, group, field)
            low, high = one.f1_interval
            lines.append(
                f"  {field:30}{one.given:5}{one.label:6}{one.right:6}  "
                f"{one.precision!s:20}{one.recall!s:20}"
                f"{one.f1:.2f} ({low:.2f} to {high:.2f})"
            )
        lines.append(f"  {'everything right':30}{part.count:17}  {part!s:20}")
    return lines


def _compared(rows: Sequence[tuple[str, list[Tally]]]) -> list[str]:
    columns = [
        (group, field) for group, listed in FIELDS.items() for field in (*listed, "")
    ]
    lines = [
        f"{'F1':32}{'names of products':48}raw materials",
        f"{'':32}"
        + "".join(f"{field or 'all right':12}" for _, field in columns).rstrip(),
    ]
    for title, tallies in rows:
        values = [
            score(tallies, group, field).f1 if field else whole(tallies, group).value
            for group, field in columns
        ]
        lines.append(f"{title:32}" + "".join(f"{value:<12.2f}" for value in values))
    return lines


def _empties(tallies: Sequence[Tally]) -> list[str]:
    lines = [f"{'Left empty':32}{'normalizer':12}label"]
    for group, title in GROUPS.items():
        for field in FIELDS[group]:
            mine, label = empty(tallies, group, field)
            lines.append(
                f"{f'{title}: {field}':32}{f'{mine.value:.0%}':12}{label.value:.0%}"
            )
    return lines


def _said(found: Registry) -> list[str]:
    one = found.ingredients
    lines = [
        f"  names                         {found.names}",
        f"  ingredients, precision        {one.precision}",
        f"  ingredients, recall           {one.recall}",
        f"  only the written, precision   {found.written}",
        f"  all of them and no more       {found.exact}",
        f"  no ingredient                 {found.no_ingredient}",
    ]
    for title, counts in (("strength", found.strengths), ("form", found.forms)):
        total = sum(counts.values())
        for kind, count in sorted(counts.items(), key=lambda each: -each[1]):
            lines.append(f"  {f'{title}: {kind}':32}{count} ({count / total:.0%})")
    return lines

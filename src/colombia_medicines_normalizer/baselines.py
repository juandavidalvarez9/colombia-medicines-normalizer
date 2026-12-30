"""Simpler ways to read a description, to know how much the rules are worth.

- `SameName` copies the fields of the CUM of another registration with the same name.
- `MostSimilar` copies the ones of the text that shares the most groups of three
  letters.
- `SimpleRules` looks for the names of the lists as whole words, and for the first
  number with a unit.

The first two need a release of the CUM and use only the registrations that are not held
out. None of them was adjusted.
"""

import re
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import duckdb
from colombia_medicines_catalog.sql import quote_text

from colombia_medicines_normalizer import forms, ingredients, sources, units
from colombia_medicines_normalizer.ingredient_rules import plain
from colombia_medicines_normalizer.normalizer import (
    EQUIVALENT,
    WRITTEN,
    Component,
    Lists,
    Normalized,
)

# What a row of the composition says that its amount comes in: "CADA 5 ML DE JARABE".
REFERENCE = re.compile(
    r"^(?:(?:POR|CADA) )*(\d+(?:[.,]\d+)?)? ?(ML|G|GRAMOS?|GR)\b(?! ?/)"
)
PER = {"ML": "mL", "G": "g", "GR": "g", "GRAMO": "g", "GRAMOS": "g"}
# The first pattern that anybody would write.
AMOUNT = re.compile(r"(\d+(?:[.,]\d+)?) ?(MG|MCG|UI|U\.I\.?|G|%)(?![A-Z])")
SIMPLE_UNITS = {
    "MG": "mg",
    "MCG": "ug",
    "UI": "[iU]",
    "U.I": "[iU]",
    "U.I.": "[iU]",
    "G": "g",
    "%": "%",
}


@dataclass(frozen=True)
class Registered:
    """A product as the CUM registers it, in the terms of the lists.

    `components` has the ingredient with its amount, and `form` the id of the form. Both
    can be empty when the CUM's text leads to nothing in the lists.
    """

    text: str
    registration: str
    components: tuple[Component, ...]
    form: str


def _paths(release: Path, *tables: str) -> dict[str, str]:
    missing = [name for name in tables if not (release / f"{name}.parquet").is_file()]
    if missing:
        raise sources.SourceError(
            [f"the release in {release} has no {name}.parquet" for name in missing]
        )
    return {
        name: quote_text((release / f"{name}.parquet").as_posix()) for name in tables
    }


def products(release: Path) -> list[Registered]:
    """Each different name of each registration, with what the CUM says of it."""
    path = _paths(release, "registros", "presentaciones", "composicion")
    with duckdb.connect() as connection:
        rows = connection.execute(
            "WITH c AS (SELECT source_dataset, expediente, consecutivocum, "
            "list_sort(list(DISTINCT [principioactivo, coalesce(cantidad, ''), "
            "coalesce(unidadmedida, ''), coalesce(unidadreferencia, '')])) AS parts "
            f"FROM read_parquet({path['composicion']}) "
            "WHERE principioactivo IS NOT NULL GROUP BY ALL) "
            "SELECT DISTINCT producto, expediente, parts, formafarmaceutica "
            f"FROM read_parquet({path['presentaciones']}) AS p "
            "LEFT JOIN c USING (source_dataset, expediente, consecutivocum) "
            f"LEFT JOIN read_parquet({path['registros']}) AS r "
            "USING (source_dataset, expediente) "
            "WHERE producto IS NOT NULL ORDER BY ALL"
        ).fetchall()
    known = Known.load()
    return [
        Registered(
            str(product),
            str(number),
            tuple(known.component(*map(str, part)) for part in parts or ()),
            known.form(str(form or "")),
        )
        for product, number, parts, form in rows
    ]


def raw_materials(release: Path) -> list[Registered]:
    """Each different long text of the composition with an equivalence."""
    path = _paths(release, "composicion")["composicion"]
    with duckdb.connect() as connection:
        rows = connection.execute(
            "SELECT DISTINCT principioactivo, expediente, coalesce(cantidad, ''), "
            "coalesce(unidadmedida, ''), coalesce(unidadreferencia, '') "
            f"FROM read_parquet({path}) WHERE principioactivo IS NOT NULL ORDER BY ALL"
        ).fetchall()
    known = Known.load()
    found = []
    for row in rows:
        text, number, *amount = map(str, row)
        if EQUIVALENT.search(plain(text)):
            one = known.component(text, *amount)
            # The CUM has one amount. It goes on the side of what the medicine has.
            one = replace(
                one,
                amount="",
                unit="",
                per_amount="",
                per_unit="",
                reference_amount=one.amount,
                reference_unit=one.unit,
            )
            found.append(Registered(text, number, (one,), ""))
    return found


@dataclass(frozen=True)
class Known:
    """The lists that lead from a text of the CUM to an id or a unit."""

    texts: Mapping[str, str]
    units: Mapping[str, str]
    forms: Mapping[str, str]

    @staticmethod
    def load() -> "Known":
        listed, variants, _ = ingredients.read()
        current = ingredients.current(listed)
        return Known(
            {row.text: current.get(row.ingredient, row.ingredient) for row in variants},
            {row.text: row.ucum for row in units.read()[1]},
            {forms.key(row.text): row.form for row in forms.read()[1]},
        )

    def component(self, text: str, amount: str, unit: str, comes_in: str) -> Component:
        """A row of the composition."""
        per = REFERENCE.match(plain(comes_in))
        return Component(
            ingredient=self.texts.get(text, ""),
            name=text,
            found=WRITTEN,
            amount=amount,
            unit=self.units.get(unit, ""),
            per_amount=(per[1] or "1").replace(",", ".") if per else "",
            per_unit=PER[per[2]] if per else "",
        )

    def form(self, text: str) -> str:
        return self.forms.get(forms.key(text), "")


def _copied(text: str, row: Registered | None) -> Normalized:
    if row is None:
        return Normalized(text, (), "", "", "", "")
    return Normalized(text, row.components, row.form, "", "", "")


class SameName:
    """Copies the CUM's fields of the same text. The most common ones, if they vary."""

    def __init__(self, rows: Iterable[Registered]) -> None:
        seen: dict[str, Counter[Registered]] = defaultdict(Counter)
        for row in rows:
            if not sources.held_out(row.registration):
                same = replace(row, text="", registration="")
                seen[plain(row.text)][same] += 1
        self._rows = {text: each.most_common(1)[0][0] for text, each in seen.items()}

    def __call__(self, text: str) -> Normalized:
        return _copied(text, self._rows.get(plain(text)))


class MostSimilar:
    """Copies the CUM's fields of the most similar text of the same kind."""

    def __init__(self, names: Sequence[Registered], raw: Sequence[Registered]) -> None:
        self._kinds = {False: _Index(names), True: _Index(raw)}

    def __call__(self, text: str) -> Normalized:
        kind = bool(EQUIVALENT.search(plain(text)))
        return _copied(text, self._kinds[kind].nearest(text))


class _Index:
    def __init__(self, rows: Iterable[Registered]) -> None:
        kept = {
            plain(row.text): row
            for row in rows
            if not sources.held_out(row.registration)
        }
        self._rows = list(kept.values())
        self._sizes: list[int] = []
        self._where: dict[str, list[int]] = defaultdict(list)
        for number, text in enumerate(kept):
            groups = _groups(text)
            self._sizes.append(len(groups))
            for group in groups:
                self._where[group].append(number)

    def nearest(self, text: str) -> Registered | None:
        groups = _groups(plain(text))
        shared = Counter(
            number for group in groups for number in self._where.get(group, ())
        )
        if not shared:
            return None
        best = max(
            shared,
            key=lambda n: (shared[n] / (len(groups) + self._sizes[n] - shared[n]), -n),
        )
        return self._rows[best]


def _groups(text: str) -> set[str]:
    padded = f"  {text} "
    return {padded[at : at + 3] for at in range(len(padded) - 2)}


class SimpleRules:
    """The names of the lists as whole words, and the first number with a unit."""

    def __init__(self, lists: Lists) -> None:
        listed = ingredients.read()[0]
        current = ingredients.current(listed)
        known = set(lists.names.values())
        names = {_words(row.name): current.get(row.id, row.id) for row in listed}
        self._names = {
            name: id for name, id in names.items() if len(name) > 3 and id in known
        }
        self._forms = {_words(form.name): form.id for form in lists.forms}

    def __call__(self, text: str) -> Normalized:
        clean = plain(text)
        found = _whole_words(clean, self._names)
        amount = AMOUNT.search(clean)
        made = [Component(ingredient=id, found=WRITTEN) for id in found]
        if amount:
            first, *rest = made or [Component()]
            number = amount[1].replace(",", ".")
            first = replace(first, amount=number, unit=SIMPLE_UNITS[amount[2]])
            made = [first, *rest]
        singular = re.sub(r"(?<=[AEO])S\b", "", clean)  # "TABLETAS RECUBIERTAS"
        form = _whole_words(singular, self._forms)
        return Normalized(text, tuple(made), form[0] if form else "", "", "", "")


def _words(text: str) -> str:
    return " ".join(re.findall(r"[A-Z0-9]+", plain(text)))


def _whole_words(text: str, names: Mapping[str, str]) -> list[str]:
    """The ids of the names that a text has, without one that is part of another."""
    words = _words(text).split()
    found: list[str] = []
    index = 0
    while index < len(words):
        for length in range(min(10, len(words) - index), 0, -1):
            if id := names.get(" ".join(words[index : index + length])):
                if id not in found:
                    found.append(id)
                index += length
                break
        else:
            index += 1
    return found


def without(rows: Iterable[Registered], texts: Collection[str]) -> list[Registered]:
    """The rows of held-out registrations with a text that is not one of `texts`."""
    taken = set(texts)
    kept = []
    for row in rows:
        key = plain(row.text)
        if sources.held_out(row.registration) and key not in taken:
            taken.add(key)
            kept.append(row)
    return kept

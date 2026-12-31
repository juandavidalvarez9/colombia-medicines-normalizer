"""The normalizer in numbers: what the test page draws under its box.

`overview` counts the lists of the package and repeats the measure of
`docs/evaluation.md`, so no number of the page is written by hand:

- `lists`: how many ingredients, brands, forms and texts of the CUM there are.
- `accuracy`: each field of the second 300 labelled descriptions, next to the simple
  rules. They are the numbers that `colnorm evaluate` prints.
- `found`: in how many of the 200 names of products the ingredient is read from the
  text, only through the brand, or not at all.
- `rankings`: the ingredients with most registrations, brands and ways to write them,
  and `ingredients` with what the page says of each one.
- `forms`: the registrations of the CUM by dosage form, most first.
- `complete`: how much of each list has an answer, and why the rest has none.

A synonym counts as its ingredient everywhere. A registration with two names of the
product can count twice in `registrations`, because the list has names. With the release
of 2026-12-16 that adds between 1 and 3 to three of the ingredients that the page shows.
"""

import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

from colombia_medicines_normalizer import (
    atc,
    baselines,
    brands,
    evaluation,
    forms,
    ingredients,
    labelling,
    sources,
)
from colombia_medicines_normalizer.normalizer import WRITTEN, Lists, Normalizer

TOP = 10  # ingredients in each ranking
EXAMPLES = 5  # texts and brands shown for an ingredient


def overview() -> dict[str, Any]:
    """The counts that the page draws, from the files of the package."""
    manifest = json.loads(
        (sources.DEFAULT_DEST / sources.MANIFEST).read_text(encoding="utf-8")
    )
    lists = _Lists()
    return {
        "snapshot": manifest["cum"]["release"].removeprefix("data-"),
        "lists": lists.sizes(),
        **_measured(),
        **lists.rankings(),
        **_forms(manifest["cum"]["registrations_without_form"]),
        "complete": lists.complete(),
    }


# The measure --------------------------------------------------------------------------


def _measured() -> dict[str, Any]:
    described = evaluation.cases()
    known = Lists.load(held_out=False)
    method = Normalizer(known).normalize
    mine = evaluation.measure(method, described)
    simple = evaluation.measure(baselines.SimpleRules(known), described)
    accuracy = []
    for group, names in evaluation.FIELDS.items():
        for field in names:
            score = evaluation.score(mine, group, field)
            accuracy.append(
                {
                    "group": group,
                    "field": field,
                    "precision": _part(score.precision),
                    "recall": _part(score.recall),
                    "f1": round(score.f1, 4),
                    "simple_f1": round(evaluation.score(simple, group, field).f1, 4),
                }
            )
    found: Counter[str] = Counter()
    for case in described:
        if case.description.group == "product":
            parts = method(case.description.text).components
            how = {row.found for row in parts if row.ingredient}
            found["written" if WRITTEN in how else "brand" if how else "none"] += 1
    registered = evaluation.through_the_brand(method, described)
    return {
        "described": Counter(case.description.group for case in described),
        "accuracy": accuracy,
        "found": {
            **{how: found[how] for how in ("written", "brand", "none")},
            "right": _part(registered.ingredients.precision),
        },
    }


def _part(part: evaluation.Part) -> dict[str, Any]:
    low, high = part.interval
    return {
        "count": part.count,
        "total": part.total,
        "value": round(part.value, 6),
        "low": round(low, 6),
        "high": round(high, 6),
    }


# The lists ----------------------------------------------------------------------------


class _Lists:
    """The lists of ingredients and brands, with each synonym as its ingredient."""

    def __init__(self) -> None:
        listed, self.variants, _ = ingredients.read()
        current = ingredients.current(listed)
        self.names = {row.id: row.name for row in listed if not row.same_as}
        self.of = {
            row.text: current.get(row.ingredient, row.ingredient)
            for row in self.variants
            if row.ingredient
        }
        self.brands = [
            (row, frozenset(current.get(id, id) for id in row.ingredients.split("+")))
            for row in brands.read()[0]
        ]
        self.codes = {row.id: row for row in ingredients.read_codes()}
        self.atc = atc.read()
        self.texts: list[sources.CumIngredient] = sources.read_list(
            sources.DEFAULT_DEST, "cum_ingredients.csv"
        )
        self.products: list[sources.CumProduct] = sources.read_list(
            sources.DEFAULT_DEST, "cum_products.csv"
        )
        # Nobody has to read the labelled descriptions by using the page.
        self.labelled = {
            row.text
            for folder, _ in labelling.SETS.values()
            for row in labelling.read(labelling.DESCRIPTIONS, folder)
        }

    def sizes(self) -> dict[str, int]:
        listed = forms.read()[0]
        return {
            "ingredients": len(self.names),
            "texts": len(self.variants),
            "brands": len({row.brand for row, _ in self.brands}),
            "forms": len(listed),
            "forms_invima": sum(
                row.sources not in ("fda", "cum_names") for row in listed
            ),
        }

    def rankings(self) -> dict[str, Any]:
        registrations: Counter[str] = Counter()
        for product in self.products:
            texts = sources.split_texts(product.ingredients)
            for id in {self.of[text] for text in texts if text in self.of}:
                registrations[id] += product.registrations
        having: dict[str, set[str]] = defaultdict(set)
        alone: dict[str, set[str]] = defaultdict(set)
        for row, ids in self.brands:
            for id in ids:
                having[id].add(row.brand)
            if len(ids) == 1 and row.flag != "incomplete":
                alone[next(iter(ids))].add(row.brand)
        counts = {
            "registrations": registrations,
            "brands": Counter({id: len(found) for id, found in having.items()}),
            "texts": Counter(self.of.values()),
        }
        rankings = {
            what: [
                {"id": id, "count": count}
                for id, count in sorted(
                    ((id, found[id]) for id in self.names if found[id]),
                    key=lambda each: (-each[1], each[0]),
                )[:TOP]
            ]
            for what, found in counts.items()
        }
        shown = {str(each["id"]) for ranking in rankings.values() for each in ranking}
        return {
            "rankings": rankings,
            "ingredients": {
                id: {
                    "name": self.names[id],
                    **{what: found[id] for what, found in counts.items()},
                    "brands_alone": len(alone[id]),
                    "unii": self.codes[id].unii,
                    "atc": self._atc(id),
                    "examples": {
                        "texts": self._texts(id),
                        "brands": self._brands(id),
                    },
                }
                for id in sorted(shown)
            },
        }

    def _texts(self, id: str) -> list[str]:
        """The texts of the CUM that write it, the ones of most registrations."""
        found = (row for row in self.texts if self.of.get(row.text) == id)
        return [row.text for row in found if row.text not in self.labelled][:EXAMPLES]

    def _atc(self, id: str) -> list[str]:
        """Its codes, most declared first, without the ones that have a warning."""
        found = [row for row in self.atc if row.id == id and not row.warning]
        found.sort(key=lambda row: (-int(row.registrations), row.atc))
        return [row.atc for row in found]

    def _brands(self, id: str) -> list[str]:
        """The brands with most registrations that have only this ingredient."""
        found = [row for row, ids in self.brands if ids == {id} and not row.flag]
        found.sort(key=lambda row: (-row.registrations, row.brand))
        return [row.brand for row in found[:EXAMPLES]]

    def complete(self) -> list[dict[str, Any]]:
        """How much of each list has an answer, and why the rest has none."""
        flags: dict[str, set[str]] = defaultdict(set)
        for row, _ in self.brands:
            flags[row.brand].add(row.flag)
        with_code = {row.id for row in self.codes.values() if row.unii}
        with_atc = {row.id for row in self.atc}
        alone = {
            self.of[row.ingredients]
            for row in self.products
            if row.ingredients in self.of
        }
        return [
            _complete(
                "texts",
                len(self.of),
                Counter(row.flag for row in self.variants if not row.ingredient),
                self._rows(set(self.names)),
            ),
            _complete(
                "brands",
                sum(found == {""} for found in flags.values()),
                Counter(
                    "ambiguous" if "ambiguous" in found else "incomplete"
                    for found in flags.values()
                    if found != {""}
                ),
            ),
            _complete(
                "atc",
                len(with_atc),
                Counter(
                    "no_code" if id in alone else "only_combined"
                    for id in self.names
                    if id not in with_atc
                ),
                self._rows(with_atc),
            ),
            _complete(
                "unii",
                len(with_code),
                Counter(row.reason for row in self.codes.values() if not row.unii),
                self._rows(with_code),
            ),
        ]

    def _rows(self, ids: Iterable[str]) -> float:
        """The part of the rows of the composition that is of these ingredients."""
        wanted = set(ids)
        rows = sum(row.components for row in self.texts)
        mine = sum(
            row.components for row in self.texts if self.of.get(row.text) in wanted
        )
        return round(mine / rows, 6)


def _complete(
    name: str, count: int, reasons: Mapping[str, int], rows: float | None = None
) -> dict[str, Any]:
    ordered = sorted(reasons.items(), key=lambda each: (-each[1], each[0]))
    return {
        "list": name,
        "count": count,
        "total": count + sum(reasons.values()),
        "reasons": [{"reason": reason, "count": n} for reason, n in ordered],
        "rows": rows,
    }


def _forms(without: int) -> dict[str, Any]:
    listed, variants = forms.read()
    known = {row.id: row for row in listed}
    leads = {row.text: row.form for row in variants if row.source == "cum"}
    written: list[sources.CumForm] = sources.read_list(
        sources.DEFAULT_DEST, "cum_dosage_forms.csv"
    )
    counts: Counter[str] = Counter()
    ways: Counter[str] = Counter()
    for row in written:
        counts[leads[row.form]] += row.registrations
        ways[leads[row.form]] += 1
    several = counts.pop("", 0)
    return {
        "forms": [
            {
                "name": known[id].name,
                "fda": known[id].fda_terms,
                "exact": known[id].fda_relation == "exact",
                "count": count,
                "texts": ways[id],
            }
            for id, count in sorted(
                counts.items(), key=lambda each: (-each[1], each[0])
            )
        ],
        "forms_without": {"several": several, "empty": without},
    }

"""Measures whether each amount of a mixture goes with its own substance.

`docs/evaluation.md` says how, and was written before the rule. It reads the names of
the mixtures held out next to what the CUM registers, also as if the lists did not have
one of their substances.
"""

import re
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from colombia_medicines_normalizer import baselines, sources
from colombia_medicines_normalizer.evaluation import Part, _alike, labelled_texts
from colombia_medicines_normalizer.ingredient_rules import plain
from colombia_medicines_normalizer.normalizer import (
    WRITTEN,
    Component,
    Lists,
    Normalizer,
)

WAYS = {
    "whole": "with the whole lists",
    "train": "without what only they have",
    "hidden": "without one of their substances",
}
VERDICTS = {
    "right": "right",
    "crossed": "crossed: it is of another one",
    "different": "different: it is of none",
    "not_registered": "of a substance not registered",
}


@dataclass(frozen=True)
class Mixture:
    """A name with what the CUM registers of every product that is called like that."""

    text: str
    parts: tuple[Component, ...]


@dataclass(frozen=True)
class Owned:
    """An amount of a name with its owner, or an owner without its amount.

    `hidden` is the substance that the lists did not have, and `verdict` is empty when
    the ingredient has no amount.
    """

    way: str
    hidden: str
    text: str
    ingredient: str
    amount: str
    verdict: str


def mixtures(release: Path, *, held_out: bool = True) -> list[Mixture]:
    """The names with a number of the products with two ingredients or more.

    The ones held out leave out the texts of the labelled sets, and the ones that are
    written the same in a registration that is not held out.
    """
    found: dict[bool, dict[str, list[baselines.Registered]]] = {True: {}, False: {}}
    for row in baselines.products(release):
        several = len({part.ingredient for part in row.components} - {""}) > 1
        if several and re.search(r"\d", row.text):
            half = found[sources.held_out(row.registration)]
            half.setdefault(plain(row.text), []).append(row)
    apart = labelled_texts() | found[False].keys() if held_out else set[str]()
    return [
        Mixture(
            rows[0].text, tuple(dict.fromkeys(p for r in rows for p in r.components))
        )
        for text, rows in sorted(found[held_out].items())
        if text not in apart
    ]


def hide(lists: Lists, ingredient: str) -> Lists:
    """The lists as if they had never had an ingredient, nor the brands with it."""
    return replace(
        lists,
        names={name: id for name, id in lists.names.items() if id != ingredient},
        texts={text: id for text, id in lists.texts.items() if id != ingredient},
        brands={
            brand: sets
            for brand, sets in lists.brands.items()
            if not any(ingredient in each for each in sets)
        },
    )


def verdict(given: Component, parts: Collection[Component]) -> str:
    """How an amount goes with the ones that the CUM registers."""
    measured = [part for part in parts if part.amount and part.unit]
    own = [part for part in measured if part.ingredient == given.ingredient]
    if not own:
        return "not_registered"
    if any(_alike(given, part) != "different" for part in own):
        return "right"
    others = (part for part in measured if part.ingredient != given.ingredient)
    crossed = any(_alike(given, part) != "different" for part in others)
    return "crossed" if crossed else "different"


def read(found: Sequence[Mixture]) -> list[Owned]:
    """Each amount with its owner, in the three ways."""
    whole = Lists.load()
    normal = Normalizer(whole)
    owned = _read("whole", "", normal, found)
    owned += _read("train", "", Normalizer(Lists.load(held_out=False)), found)
    by_substance: dict[str, list[Mixture]] = defaultdict(list)
    for each in found:
        written = {
            part.ingredient
            for part in normal.normalize(each.text).components
            if part.found == WRITTEN
        }
        for ingredient in written if len(written) > 1 else ():
            by_substance[ingredient].append(each)
    for ingredient, some in sorted(by_substance.items()):
        without = Normalizer(hide(whole, ingredient))
        owned += _read("hidden", ingredient, without, some)
    return owned


def _read(
    way: str, hidden: str, method: Normalizer, found: Iterable[Mixture]
) -> list[Owned]:
    return [
        Owned(
            way,
            hidden,
            each.text,
            part.ingredient,
            f"{part.amount} {part.unit}".strip(),
            verdict(part, each.parts) if part.amount else "",
        )
        for each in found
        for part in method.normalize(each.text).components
        if part.ingredient
    ]


def report(found: Sequence[Mixture], owned: Sequence[Owned]) -> str:
    """The amounts with an owner, by whether they are its own, as text."""
    lines = [f"The names of {len(found)} mixtures held out"]
    for way, title in WAYS.items():
        rows = [row for row in owned if row.way == way]
        counts = Counter(row.verdict for row in rows if row.verdict)
        readings = {(row.hidden, row.text) for row in rows}
        wrong = {(r.hidden, r.text) for r in rows if r.verdict == "crossed"}
        lines.append(f"{title}, {len(readings)} readings that name something")
        lines.append(f"  {'amounts with an owner':40}{counts.total():5}")
        for name, said in VERDICTS.items():
            lines.append(
                f"  {said:40}{counts[name]:5}  {Part(counts[name], counts.total())}"
            )
        part = Part(len(wrong), len(readings))
        lines.append(f"  {'readings with a crossed amount':40}{len(wrong):5}  {part}")
    return "\n".join(lines)

"""The brands of the CUM, each with the active ingredients it has.

The CUM writes the brand, the strength and the form of a product in one name.
Two files:

- `brands.csv` has one row per brand and set of ingredients. A brand with more
  than one set is flagged `ambiguous`: its name alone does not say what it has.
- `brand_overrides.csv` is written by hand: the names that the rules of `brand_rules`
  read wrong.

`generate` makes the first from the products of the CUM. The rules learn the
companies and the words of the ingredients without the registrations held out to
measure them, and then read every product. `check` lists every rule the files
break.
"""

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from colombia_medicines_normalizer import ingredients, sources
from colombia_medicines_normalizer.brand_rules import FORMS, Product, Reader
from colombia_medicines_normalizer.ingredient_rules import plain, squash
from colombia_medicines_normalizer.ingredients import Variant, to_csv
from colombia_medicines_normalizer.sources import CumProduct, split_texts

DEFAULT_DIR = Path(__file__).parent / "data" / "brands"
BRANDS = "brands.csv"
OVERRIDES = "brand_overrides.csv"
FLAGS = ("", "ambiguous", "incomplete")
SCOPES = ("brand", "product")
SPLITS = ("train", "held_out")
REVIEWED = ("yes", "no")
# A text with one of these flags has an ingredient that nobody could name.
UNNAMED = ("groups", "contradiction", "unclear")


class BrandsError(Exception):
    """The list of brands cannot be read or made again."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = tuple(problems)


@dataclass(frozen=True)
class Brand:
    """A brand and one set of active ingredients it is registered with.

    `ingredients` joins the ids of their current names with "+", in alphabetical
    order: paracetamol, also for a product with acetaminofén. `split` is
    `held_out` when every registration with them is held out.
    """

    brand: str
    ingredients: str
    registrations: int
    flag: str
    split: str
    note: str
    reviewed: str


@dataclass(frozen=True)
class Override:
    """A name that the rules read wrong, solved by hand.

    `scope` says what `text` is: the `brand` that the rules give, or the whole
    name of a `product`. `brand` is the right one, or empty when there is none.
    """

    scope: str
    text: str
    brand: str
    note: str


FILES: dict[str, type] = {BRANDS: Brand, OVERRIDES: Override}


def read(folder: Path = DEFAULT_DIR) -> tuple[list[Brand], list[Override]]:
    """Read the brands and the overrides. Raises `BrandsError`."""
    rows = [
        replace(row, registrations=int(row.registrations))
        for row in _read(folder, BRANDS, Brand)
    ]
    return rows, _read(folder, OVERRIDES, Override)


# Making the list ----------------------------------------------------------------


def generate(
    products: Sequence[CumProduct],
    variants: Iterable[Variant],
    overrides: Sequence[Override] = (),
    reviewed: Collection[tuple[str, str]] = (),
    current: Mapping[str, str] | None = None,
) -> list[Brand]:
    """The brands, in alphabetical order.

    `reviewed` has the brand, as `squash` leaves it, and the ingredients of the
    rows that a person has reviewed: a row stays reviewed when only its spaces,
    its signs or an Ñ change. `current` leads each synonym to its ingredient.
    """
    found = read_products(products, variants, overrides)
    known = {row.text: row for row in variants}
    spellings: dict[str, Counter[str]] = defaultdict(Counter)
    sets: dict[str, Counter[tuple[str, bool]]] = defaultdict(Counter)
    learned: set[tuple[str, tuple[str, bool]]] = set()
    for product, brand in zip(products, found, strict=True):
        if brand:
            key, has = (
                squash(brand),
                composition(split_texts(product.ingredients), known, current or {}),
            )
            spellings[key][brand] += product.registrations
            sets[key][has] += product.registrations
            if _in_train(product):
                learned.add((key, has))
    notes = {squash(row.brand): row.note for row in overrides if row.brand}
    rows = []
    for key, compositions in sets.items():
        names = spellings[key]
        brand = min(names, key=lambda name: (-names[name], "-" not in name, name))
        for has, registrations in compositions.items():
            ids, whole = has
            flag = "ambiguous" if len(compositions) > 1 else ""
            row = Brand(
                brand=brand,
                ingredients=ids,
                registrations=registrations,
                flag=flag if whole else "incomplete",
                split="train" if (key, has) in learned else "held_out",
                note=notes.get(key, ""),
                reviewed="yes" if (key, ids) in reviewed else "no",
            )
            rows.append(row)
    return sorted(rows, key=lambda row: (row.brand, row.ingredients, row.flag))


def read_products(
    products: Sequence[CumProduct],
    variants: Iterable[Variant],
    overrides: Sequence[Override] = (),
) -> list[str]:
    """The brand of each product, or an empty text when its name has none.

    What only the registrations held out have is read, but teaches nothing.
    """
    known: dict[str, Variant] = {}
    names: set[str] = set()
    for row in variants:
        known[row.text] = row
        if row.split == "train":
            names |= set(re.findall("[A-Z]{4,}", plain(row.ingredient)))
    asked = [
        Product(
            row.product,
            tuple(
                _about(known[text]) if text in known else text
                for text in split_texts(row.ingredients)
            ),
        )
        for row in products
    ]
    learned = [p for row, p in zip(products, asked, strict=True) if _in_train(row)]
    reader = Reader(learned, names - FORMS)
    whole = {row.text: row.brand for row in overrides if row.scope == "product"}
    fixed = {squash(row.text): row.brand for row in overrides if row.scope == "brand"}
    found = []
    for product in asked:
        brand = whole.get(product.name)
        if brand is None:
            brand = reader.read(product)
            brand = fixed.get(squash(brand), brand)
        found.append(_with_enye(brand, product.name))
    return found


def _in_train(product: CumProduct) -> bool:
    return product.registrations > product.held_out_registrations


def _with_enye(brand: str, name: str) -> str:
    """The brand with the Ñ of the name: "DOLEX NIÑOS". The rules read an N."""
    capitals = unicodedata.normalize("NFC", name).upper()
    if "Ñ" not in capitals:
        return brand
    letters = "".join(c if c == "Ñ" else plain(c)[:1] or " " for c in capitals)
    without = letters.replace("Ñ", "N")
    found = []
    for word in brand.split():
        at = without.find(word)
        found.append(word if at < 0 else letters[at : at + len(word)])
    return " ".join(found)


def composition(
    texts: Iterable[str], variants: Mapping[str, Variant], current: Mapping[str, str]
) -> tuple[str, bool]:
    """The ids of the ingredients of a product, and whether they are all there."""
    rows = [variants.get(text) for text in texts]
    found = {row.ingredient for row in rows if row and row.ingredient}
    ids = {current.get(each, each) for each in found}
    unnamed = any(row is None or row.flag in UNNAMED for row in rows)
    return "+".join(sorted(ids)), bool(ids) and not unnamed


def _about(row: Variant) -> str:
    name = row.ingredient.replace("-", " ")
    return f"{row.declared} {row.reference} {name}"


# Checking the list ----------------------------------------------------------------


def check(
    folder: Path = DEFAULT_DIR,
    ingredients_dir: Path = ingredients.DEFAULT_DIR,
    source_dir: Path = sources.DEFAULT_DEST,
) -> list[str]:
    """Every rule the list in `folder` breaks; empty if it breaks none."""
    rows, overrides = read(folder)
    made = _made(folder, ingredients_dir, source_dir)
    problems = [*_check_overrides(overrides), *_lost(rows, made, ingredients_dir)]
    for row in rows:
        if row.flag not in FLAGS:
            problems.append(f"{row.brand}: unknown flag {row.flag!r}")
        if row.split not in SPLITS:
            problems.append(f"{row.brand}: unknown split {row.split!r}")
        if row.reviewed not in REVIEWED:
            problems.append(f"{row.brand}: reviewed should be yes or no")
    text = (folder / BRANDS).read_text(encoding="utf-8")
    if not problems and text != to_csv(made, Brand):
        problems.append(
            f"{BRANDS}: is not what the rules and overrides give; run `colnorm brands`"
        )
    return problems


def write(
    folder: Path = DEFAULT_DIR,
    ingredients_dir: Path = ingredients.DEFAULT_DIR,
    source_dir: Path = sources.DEFAULT_DEST,
) -> int:
    """Make the list again and return its number of rows.

    Raises `BrandsError`, and writes nothing, when a reviewed row would be lost.
    """
    made = _made(folder, ingredients_dir, source_dir)
    if (folder / BRANDS).exists() and (
        lost := _lost(read(folder)[0], made, ingredients_dir)
    ):
        raise BrandsError(lost)
    (folder / BRANDS).write_text(to_csv(made, Brand), encoding="utf-8", newline="")
    return len(made)


def _made(folder: Path, ingredients_dir: Path, source_dir: Path) -> list[Brand]:
    products: list[CumProduct] = sources.read_list(source_dir, "cum_products.csv")
    names, variants, _ = ingredients.read(ingredients_dir)
    current = ingredients.current(names)
    overrides: list[Override] = _read(folder, OVERRIDES, Override)
    reviewed: set[tuple[str, str]] = set()
    if (folder / BRANDS).exists():
        rows, _ = read(folder)
        reviewed = {
            (squash(r.brand), _now(r.ingredients, current))
            for r in rows
            if r.reviewed == "yes"
        }
    return generate(products, variants, overrides, reviewed, current)


def _now(ids: str, current: Mapping[str, str]) -> str:
    """The same ingredients with the ids of their current names."""
    return "+".join(sorted({current.get(each, each) for each in ids.split("+")}))


def _lost(rows: list[Brand], made: list[Brand], ingredients_dir: Path) -> list[str]:
    current = ingredients.current(ingredients.read(ingredients_dir)[0])
    now = {(squash(row.brand), row.ingredients) for row in made}
    return [
        f"{row.brand} ({row.ingredients}): reviewed, but the rules or the CUM no "
        "longer give it"
        for row in rows
        if row.reviewed == "yes"
        and (squash(row.brand), _now(row.ingredients, current)) not in now
    ]


def _check_overrides(overrides: list[Override]) -> list[str]:
    problems = []
    # A name of a product is looked up as the CUM writes it, a brand is not.
    keys = [
        row.text if row.scope == "product" else squash(row.text) for row in overrides
    ]
    count = Counter(zip((row.scope for row in overrides), keys, strict=True))
    for row, key in zip(overrides, keys, strict=True):
        if row.scope not in SCOPES:
            problems.append(f"{row.text!r}: unknown scope {row.scope!r}")
        if count[row.scope, key] > 1:
            problems.append(f"{row.text!r}: has more than one override")
        if row.brand != " ".join(plain(row.brand).split()):
            problems.append(f"{row.text!r}: the brand should be in plain capitals")
    return problems


def _read(folder: Path, name: str, kind: type) -> list[Any]:
    try:
        return ingredients._read(folder, name, kind)
    except ingredients.IngredientsError as error:
        raise BrandsError(list(error.problems)) from None

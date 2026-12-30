"""One list of active ingredients, built from the texts of the CUM.

The CUM writes the ingredient, its salt, the amount and what the amount is
equivalent to in one text, and spells each in many ways. Six files:

- `ingredients.csv` has one row per ingredient, named without its salt. A name
  that is a synonym of another one says which in `same_as`.
- `ingredient_variants.csv` has every text of the CUM with the ingredient it
  leads to and what the text says about it: salt, reference and amounts.
- `overrides.csv` is written by hand: the misspellings and the texts that the
  rules of `ingredient_rules` cannot read.
- `synonyms.csv` is written by hand: the names of one substance, each with the
  evidence that they are the same.
- `names.csv` is written by hand: the names to show that are not just what the
  CUM writes most, or whose source is another one.
- `ingredient_codes.csv` has the FDA's code of each ingredient, its UNII, or
  why it has none. It was matched outside this package.

`generate` makes the first two from the CUM and the files by hand, and keeps the
rows a person has reviewed. `check` lists every rule the files break.
"""

import csv
import io
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import astuple, dataclass, fields, replace
from pathlib import Path
from typing import Any

from colombia_medicines_normalizer import sources
from colombia_medicines_normalizer.ingredient_rules import (
    Reader,
    Split,
    plain,
    squash,
    vocabulary,
)
from colombia_medicines_normalizer.sources import CumIngredient

DEFAULT_DIR = Path(__file__).parent / "data" / "ingredients"
INGREDIENTS = "ingredients.csv"
VARIANTS = "ingredient_variants.csv"
OVERRIDES = "overrides.csv"
SYNONYMS = "synonyms.csv"
NAMES = "names.csv"
CODES = "ingredient_codes.csv"
METHODS = ("rule", "manual")
FLAGS = ("", "typo", "groups", "not_active", "contradiction", "unclear")
# What a text with one of these flags says is not one ingredient.
WITHOUT_INGREDIENT = ("groups", "not_active", "contradiction", "unclear")
AMOUNT_SIDES = ("", "declared", "reference", "both")
SPLITS = ("train", "held_out")
SCOPES = ("name", "text")
REVIEWED = ("yes", "no")
NAME_SOURCES = ("cum", "chembl")
# What says that two names are one substance, from the strongest to the weakest.
BASES = (
    "structure",
    "record",
    "ester",
    "source",
    "cum_text",
    "product",
    "same_words",
    "spelling",
)
# What says that a UNII is the ingredient's, from the strongest to the weakest.
CODE_BASES = ("structure", "fda_name", "translated_name")
# Why an ingredient has no UNII.
CODE_REASONS = (
    "not_found",
    "not_confirmed",
    "several",
    "other_substance",
    "not_looked_up",
)
ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
UNII = re.compile(r"[0-9A-Z]{10}")


class IngredientsError(Exception):
    """A file of the list does not have the expected columns."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = tuple(problems)


@dataclass(frozen=True)
class Ingredient:
    """An active ingredient, without its salt.

    `same_as` is the id of the current name of the same substance, or empty when
    this is the current one.
    """

    id: str
    name: str
    name_source: str
    same_as: str
    note: str
    reviewed: str


@dataclass(frozen=True)
class Variant:
    """A text of the CUM and the ingredient it leads to.

    `declared` and `reference` are the two sides of an equivalence.
    `stated_amount` and `stated_unit` are the ones written in the text, and
    `amount_of` says which side they measure. `ingredient` is empty only for
    a text with one of the flags in `WITHOUT_INGREDIENT`.
    """

    text: str
    ingredient: str
    declared: str
    salt: str
    reference: str
    stated_amount: str
    stated_unit: str
    amount_of: str
    method: str
    flag: str
    split: str
    note: str
    reviewed: str


@dataclass(frozen=True)
class Override:
    """A name or a whole text that the rules cannot read, solved by hand.

    `scope` says what `text` is: a `name` that the rules give, or a whole
    `text` of the CUM. `ingredient` is the id it leads to.
    """

    scope: str
    text: str
    ingredient: str
    flag: str
    note: str


@dataclass(frozen=True)
class Synonym:
    """A name of the CUM that is another name of the ingredient `same_as`.

    `basis` is the kind of evidence and `evidence` the evidence itself. `salt` is
    the salt or ester that the name has and the ingredient does not.
    """

    id: str
    same_as: str
    basis: str
    salt: str
    evidence: str


@dataclass(frozen=True)
class Name:
    """The name to show for an ingredient, and where it comes from."""

    id: str
    name: str
    source: str
    note: str


@dataclass(frozen=True)
class Code:
    """The FDA's code of the ingredient `id`, its UNII, or the reason for none.

    `parent_unii` is the substance that the source relates it to: itself, an ion
    or what the body turns it into. `basis` is the kind of evidence and `evidence`
    the evidence itself.
    """

    id: str
    unii: str
    parent_unii: str
    basis: str
    evidence: str
    reason: str
    reviewed: str


FILES: dict[str, type] = {
    INGREDIENTS: Ingredient,
    VARIANTS: Variant,
    OVERRIDES: Override,
    SYNONYMS: Synonym,
    NAMES: Name,
    CODES: Code,
}


def read(
    folder: Path = DEFAULT_DIR,
) -> tuple[list[Ingredient], list[Variant], list[Override]]:
    """Read the ingredients, variants and overrides. Raises `IngredientsError`."""
    return (
        _read(folder, INGREDIENTS, Ingredient),
        _read(folder, VARIANTS, Variant),
        _read(folder, OVERRIDES, Override),
    )


def read_synonyms(folder: Path = DEFAULT_DIR) -> tuple[list[Synonym], list[Name]]:
    """Read the synonyms and the names. Raises `IngredientsError`."""
    return _read(folder, SYNONYMS, Synonym), _read(folder, NAMES, Name)


def read_codes(folder: Path = DEFAULT_DIR) -> list[Code]:
    """Read the codes of the ingredients. Raises `IngredientsError`."""
    return _read(folder, CODES, Code)


def current(ingredients: Iterable[Ingredient]) -> dict[str, str]:
    """The id of the current name of each ingredient that is a synonym."""
    return {row.id: row.same_as for row in ingredients if row.same_as}


def slug(name: str) -> str:
    """The id of a name: "Ácido fólico" is "acido-folico"."""
    return re.sub(r"[^a-z0-9]+", "-", plain(name).lower()).strip("-")


# Making the list ----------------------------------------------------------------


def generate(
    texts: Sequence[CumIngredient],
    overrides: Sequence[Override] = (),
    kept: tuple[Sequence[Ingredient], Sequence[Variant]] = ((), ()),
    synonyms: Sequence[Synonym] = (),
    names: Sequence[Name] = (),
) -> tuple[list[Ingredient], list[Variant]]:
    """The two lists, in alphabetical order.

    Words and names are counted without the held-out registrations, so what
    is measured on those texts says how the rules do on texts never seen.
    `kept` is the list as it is: its reviewed rows stay as they are, and an
    id never changes. A text leads to the name it uses, also when that name is a
    synonym: `same_as` says which ingredient it is.
    """
    seen = {row.text: row.registrations - row.held_out_registrations for row in texts}
    reader = Reader(vocabulary(seen.items()))
    splits = _agree({row.text: reader.read(row.text) for row in texts})
    fixed = {squash(row.text): row for row in overrides if row.scope == "name"}
    by_hand = {row.text: row for row in overrides if row.scope == "text"}
    spellings: dict[str, Counter[str]] = defaultdict(Counter)
    for row in texts:
        name = splits[row.text].name
        if name:
            spellings[squash(name)][name] += seen[row.text]
    accents = _accents(row.text for row in texts)

    old_ingredients, old_variants = kept
    known = {squash(row.id): row for row in old_ingredients}
    reviewed = {row.text: row for row in old_variants if row.reviewed == "yes"}
    ingredients: dict[str, Ingredient] = {}

    def ingredient(wanted: str, unwritten: str = "") -> str:
        old = known.get(wanted)
        written = spellings.get(wanted)
        # An override may lead to a name that no text of the CUM spells right.
        best = unwritten.replace("-", " ").upper() or wanted
        if written:
            best = min(written, key=lambda name: (-written[name], name))
        shown = _display(best, accents)
        row = old or Ingredient(slug(best), shown, "cum", "", "", "no")
        if row.reviewed == "no":
            row = replace(row, name=shown)
        return ingredients.setdefault(wanted, row).id

    salts = {row.id: row for row in synonyms if row.salt}
    variants = []
    for row in sorted(texts, key=lambda row: row.text):
        if row.text in reviewed:
            variants.append(reviewed[row.text])
            if kept_id := reviewed[row.text].ingredient:
                ingredient(squash(kept_id), kept_id)
            continue
        split, method, unwritten = splits[row.text], "rule", ""
        wanted = squash(split.name)
        spelled = split.name
        if wanted in fixed:
            fix, method = fixed[wanted], "manual"
            if not split.note or not fix.ingredient:
                note = fix.note or f"El CUM escribe {spelled}"
                split = replace(split, flag=fix.flag, note=note)
            wanted, unwritten = squash(fix.ingredient), fix.ingredient
            if split.salt and _names_salt(fix.ingredient, split.salt):
                split = replace(split, salt="")
        if row.text in by_hand:
            fix, method = by_hand[row.text], "manual"
            split = replace(split, flag=fix.flag, note=fix.note)
            wanted, unwritten = squash(fix.ingredient), fix.ingredient
            if _names_salt(fix.ingredient, split.salt):
                split = replace(split, salt="")
        found = ingredient(wanted, unwritten) if wanted else ""
        if found and not split.salt:
            salt = reader.salt_beside(row.text, found.replace("-", " "))
            if salt and not _names_salt(found, salt):
                split = replace(split, salt=salt)
        if found in salts:
            split = replace(split, salt=_with_salt(split.salt, salts[found]))
        variants.append(_variant(row, split, found, method))
    rows = _named(ingredients.values(), synonyms, names)
    return sorted(rows, key=lambda row: row.id), variants


def with_every_ingredient(
    codes: Iterable[Code], ingredients: Iterable[Ingredient]
) -> list[Code]:
    """One row per ingredient that is not a synonym, in alphabetical order.

    A new ingredient gets a row that says that nobody has looked for its UNII.
    """
    known = {row.id: row for row in codes}
    ids = sorted(row.id for row in ingredients if not row.same_as)
    return [
        known.get(each) or Code(each, "", "", "", "", "not_looked_up", "no")
        for each in ids
    ]


def unii_is_well_formed(unii: str) -> bool:
    """Whether the last character is the one that the first nine give."""
    if not UNII.fullmatch(unii):
        return False
    return sum(int(each, 36) for each in unii[:9]) % 36 == int(unii[9], 36)


def _with_salt(salt: str, synonym: Synonym) -> str:
    """The salt of a text whose name has one of its own: "METILO CLORHIDRATO"."""
    if synonym.basis == "ester" and salt and salt not in synonym.salt:
        return f"{synonym.salt} {salt}"
    return salt or synonym.salt


def _named(
    rows: Iterable[Ingredient], synonyms: Iterable[Synonym], names: Iterable[Name]
) -> list[Ingredient]:
    """The ingredients with what the two files written by hand say of them."""
    same_as = {row.id: row.same_as for row in synonyms}
    shown = {row.id: row for row in names}
    done = []
    for row in rows:
        new = replace(row, name_source="cum", same_as=same_as.get(row.id, ""), note="")
        if name := shown.get(row.id):
            new = replace(
                new,
                name=name.name,
                name_source=name.source,
                note=name.note,
                # Nobody has reviewed a name that has just changed.
                reviewed=row.reviewed if name.name == row.name else "no",
            )
        done.append(new)
    return done


def _names_salt(ingredient: str, salt: str) -> bool:
    """Whether the ingredient is named by its compound, as "sulfato-de-zinc" is."""
    parts = ingredient.upper().split("-")
    # "SODICO" and "SODIO" share their first four letters.
    return all(any(part.startswith(w[:4]) for part in parts) for w in salt.split())


def _agree(splits: dict[str, Split]) -> dict[str, Split]:
    """The same reading for the texts that differ only in accents, spaces or signs.

    When the rules read them in different ways, the reading of most of them
    stays; between two, the one whose name more texts have.
    """

    def outcome(split: Split) -> str:
        return squash(split.name) or split.flag

    common = Counter(outcome(split) for split in splits.values())
    alike: dict[str, list[str]] = defaultdict(list)
    for text in sorted(splits):
        alike[squash(text)].append(text)
    agreed = dict(splits)
    for group in alike.values():
        found = Counter(outcome(splits[text]) for text in group)
        if len(found) == 1:
            continue
        best = min(found, key=lambda name: (-found[name], -common[name], name))
        chosen = next(splits[text] for text in group if outcome(splits[text]) == best)
        for text in group:
            if outcome(splits[text]) != best:
                agreed[text] = replace(
                    splits[text],
                    name=chosen.name,
                    salt=chosen.salt,
                    flag=chosen.flag,
                    note=chosen.note,
                )
    return agreed


def _variant(row: CumIngredient, split: Split, ingredient: str, method: str) -> Variant:
    held_out = row.held_out_registrations == row.registrations
    return Variant(
        text=row.text,
        ingredient=ingredient,
        declared=split.declared,
        salt=split.salt,
        reference=split.reference,
        stated_amount=split.stated_amount,
        stated_unit=split.stated_unit,
        amount_of=split.amount_of,
        method=method,
        flag=split.flag,
        split="held_out" if held_out else "train",
        note=split.note,
        reviewed="no",
    )


# The name people read -------------------------------------------------------------

ACUTE = str.maketrans("AEIOU", "ÁÉÍÓÚ")
# Endings that always carry an accent in Spanish, which the CUM often leaves out.
ENDINGS = (
    (re.compile(r"(?<=[AEO])INA$"), "ÍNA"),  # cafeína, bupivacaína, fenitoína
    (re.compile(r"(?<=SART)AN$"), "ÁN"),  # losartán
    (re.compile(r"(?<=TRIPT)AN$"), "ÁN"),  # sumatriptán
    (re.compile(r"(?<=SENT)AN$"), "ÁN"),  # bosentán
    (re.compile(r"OSIDO$"), "ÓSIDO"),  # etopósido
    (re.compile(r"^NIQUEL$"), "NÍQUEL"),
    (re.compile(r"^TRICLOSAN$"), "TRICLOSÁN"),
)


def _accents(texts: Iterable[str]) -> dict[str, str]:
    """The accented spelling of each word that the CUM writes with accents."""
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for text in texts:
        composed = unicodedata.normalize("NFC", text.upper())
        for word in set(re.findall(r"[A-ZÁÉÍÓÚÜÑ]{2,}", composed)):
            counts[plain(word)][word] += 1
    accents = {}
    for word, found in counts.items():
        accented = {form: n for form, n in found.items() if form != word}
        if accented and max(accented.values()) >= 2:
            accents[word] = min(accented, key=lambda form: (-accented[form], form))
    return accents


def _accented(word: str, accents: dict[str, str]) -> str:
    """The word with its accent, by its ending or else as the CUM writes it."""
    for ending, accented in ENDINGS:
        if ending.search(word):
            return ending.sub(accented, word)
    # "tranexámico": the accent goes before the ending, except in "benzoico".
    found = re.fullmatch(r"(\w*)([AEIOU])([^AEIOU]+IC[OA])(?<!IFICA)", word)
    if found and len(word) > 5:
        return found[1] + str.translate(found[2], ACUTE) + found[3]
    return word if word.endswith("OICO") else accents.get(word, word)


# "Citrato de galio Ga-67" is written with the symbol of the element.
ISOTOPES = frozenset({"Mo", "Ga", "Tl", "Lu", "Ra", "Sr", "Tc", "In"})


def _display(name: str, accents: dict[str, str]) -> str:
    """The name in lowercase with its accents, and capitals only where usual."""

    def word(match: re.Match[str]) -> str:
        text = match[0]
        after = name[match.end() : match.end() + 1]
        roman = re.fullmatch(r"[IVX]+", text)
        alone = len(text) == 1 and (
            text not in "YEOA"
            or name[: match.start()].endswith(("VITAMINA ", "HEPATITIS ", "TIPO "))
        )
        if text.title() in ISOTOPES and re.match(r"[ -]\d{2,3}\b", name[match.end() :]):
            return text.title()
        if alone or roman or after.isdigit():
            return text
        if text == "A" and (match.end() == len(name) or after == "("):
            return text
        return _accented(text, accents).lower()

    shown = re.sub(r"[A-Z]+", word, name)
    shown = re.sub(rf"\b({'|'.join(sorted(ISOTOPES))}) (?=\d{{2,3}}\b)", r"\1-", shown)
    return shown[:1].upper() + shown[1:]


# Checking the list ----------------------------------------------------------------


def check(
    folder: Path = DEFAULT_DIR, source_dir: Path = sources.DEFAULT_DEST
) -> list[str]:
    """Every rule the list in `folder` breaks; empty if it breaks none."""
    ingredients, variants, overrides = read(folder)
    synonyms, names = read_synonyms(folder)
    texts: list[CumIngredient] = sources.read_list(source_dir, "cum_ingredients.csv")
    problems = [
        *_check_ingredients(ingredients, variants),
        *_check_variants(variants, ingredients, texts),
        *_check_overrides(overrides, ingredients, texts),
        *_check_synonyms(synonyms, ingredients),
        *_check_names(names, synonyms, ingredients),
        *_check_codes(read_codes(folder), ingredients),
    ]
    if not problems:
        made = generate(texts, overrides, (ingredients, variants), synonyms, names)
        lists: tuple[tuple[str, Iterable[Any]], ...]
        lists = ((INGREDIENTS, made[0]), (VARIANTS, made[1]))
        for name, rows in lists:
            if (folder / name).read_text(encoding="utf-8") != to_csv(rows, FILES[name]):
                problems.append(
                    f"{name}: is not what the rules and the files by hand give; "
                    "run `colnorm ingredients`"
                )
        fresh = generate(texts, overrides, (ingredients, []), synonyms, names)[1]
        problems.extend(_changed_reviews(variants, {row.text: row for row in fresh}))
    return problems


def _changed_reviews(
    variants: Iterable[Variant], now: Mapping[str, Variant]
) -> list[str]:
    """The reviewed texts that the rules would now lead somewhere else."""
    return [
        f"{row.text!r}: reviewed as {row.ingredient or row.flag!r}, but the rules "
        f"now give {now[row.text].ingredient or now[row.text].flag!r}"
        for row in variants
        if row.reviewed == "yes"
        and (row.ingredient, row.salt) != (now[row.text].ingredient, now[row.text].salt)
    ]


def write(
    folder: Path = DEFAULT_DIR, source_dir: Path = sources.DEFAULT_DEST
) -> dict[str, int]:
    """Make the two lists again from the CUM and the files by hand in `folder`.

    The file of codes gets a row for each new ingredient. Returns the number of
    rows of the two lists.
    """
    texts: list[CumIngredient] = sources.read_list(source_dir, "cum_ingredients.csv")
    overrides: list[Override] = _read(folder, OVERRIDES, Override)
    synonyms, names = read_synonyms(folder)
    codes = read_codes(folder) if (folder / CODES).exists() else []
    kept: tuple[list[Ingredient], list[Variant]] = ([], [])
    if (folder / INGREDIENTS).exists() and (folder / VARIANTS).exists():
        kept = (
            _read(folder, INGREDIENTS, Ingredient),
            _read(folder, VARIANTS, Variant),
        )
    made = generate(texts, overrides, kept, synonyms, names)
    lists: tuple[tuple[str, Iterable[Any]], ...]
    lists = (
        (INGREDIENTS, made[0]),
        (VARIANTS, made[1]),
        (CODES, with_every_ingredient(codes, made[0])),
    )
    for name, rows in lists:
        (folder / name).write_text(
            to_csv(rows, FILES[name]), encoding="utf-8", newline=""
        )
    return {INGREDIENTS: len(made[0]), VARIANTS: len(made[1])}


def to_csv(rows: Iterable[Any], kind: type) -> str:
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(field.name for field in fields(kind))
    writer.writerows(astuple(row) for row in rows)
    return text.getvalue()


def _read(folder: Path, name: str, kind: type) -> list[Any]:
    columns = [field.name for field in fields(kind)]
    with (folder / name).open(encoding="utf-8", newline="") as file:
        rows = csv.reader(file)
        if next(rows, []) != columns:
            raise IngredientsError(
                [f"{name}: the columns should be {', '.join(columns)}"]
            )
        return [kind(*row) for row in rows]


def _check_ingredients(
    ingredients: list[Ingredient], variants: list[Variant]
) -> list[str]:
    problems: list[str] = []
    ids = Counter(row.id for row in ingredients)
    names = Counter(plain(row.name) for row in ingredients)
    used = {row.ingredient for row in variants}
    for row in ingredients:
        if not ID.fullmatch(row.id):
            problems.append(
                f"{row.id!r}: the id should be lowercase words joined by hyphens"
            )
        if ids[row.id] > 1:
            problems.append(f"{row.id}: the id is repeated")
        if not row.name or names[plain(row.name)] > 1:
            problems.append(f"{row.id}: the name {row.name!r} is empty or repeated")
        if row.name_source not in NAME_SOURCES:
            problems.append(f"{row.id}: unknown name_source {row.name_source!r}")
        if row.reviewed not in REVIEWED:
            problems.append(f"{row.id}: reviewed should be yes or no")
        if row.id not in used:
            problems.append(f"{row.id}: no text leads to this ingredient")
    return problems


def _check_variants(
    variants: list[Variant], ingredients: list[Ingredient], texts: list[CumIngredient]
) -> list[str]:
    problems: list[str] = []
    ids = {row.id for row in ingredients}
    count = Counter(row.text for row in variants)
    leads: dict[str, set[str]] = defaultdict(set)
    allowed = {
        "amount_of": AMOUNT_SIDES,
        "method": METHODS,
        "flag": FLAGS,
        "split": SPLITS,
        "reviewed": REVIEWED,
    }
    for row in variants:
        for column, values in allowed.items():
            if getattr(row, column) not in values:
                problems.append(
                    f"{row.text!r}: unknown {column} {getattr(row, column)!r}"
                )
        if bool(row.ingredient) == (row.flag in WITHOUT_INGREDIENT):
            problems.append(
                f"{row.text!r}: a text leads to an ingredient, or its flag says why not"
            )
        elif row.ingredient and row.ingredient not in ids:
            problems.append(f"{row.text!r}: unknown ingredient {row.ingredient!r}")
        amounts, units = row.stated_amount.split("; "), row.stated_unit.split("; ")
        sides = {"": 0, "both": 2}.get(row.amount_of, 1)
        if len([a for a in amounts if a]) != sides or len(amounts) != len(units):
            problems.append(f"{row.text!r}: the amounts do not fit amount_of")
        leads[squash(row.text)].add(row.ingredient or row.flag)
    listed = {row.text for row in texts}
    problems.extend(
        f"{text!r}: the text has {count[text]} variants, not one"
        for text in sorted(listed)
        if count[text] != 1
    )
    problems.extend(
        f"{text!r}: the CUM no longer has this text"
        for text in sorted(set(count) - listed)
    )
    problems.extend(
        f"{text!r}: texts that read the same lead to different places: "
        + ", ".join(sorted(found))
        for text, found in leads.items()
        if len(found) > 1
    )
    return problems


def _check_overrides(
    overrides: list[Override], ingredients: list[Ingredient], texts: list[CumIngredient]
) -> list[str]:
    problems: list[str] = []
    ids = {row.id for row in ingredients}
    listed = {row.text for row in texts}
    count = Counter((row.scope, squash(row.text)) for row in overrides)
    for row in overrides:
        if row.scope not in SCOPES:
            problems.append(f"{row.text!r}: unknown scope {row.scope!r}")
        if row.scope == "text" and row.text not in listed:
            problems.append(f"{row.text!r}: the CUM has no such text")
        if row.scope == "name" and count[row.scope, squash(row.text)] > 1:
            problems.append(f"{row.text!r}: the name has more than one override")
        if row.flag not in FLAGS:
            problems.append(f"{row.text!r}: unknown flag {row.flag!r}")
        if bool(row.ingredient) == (row.flag in WITHOUT_INGREDIENT):
            problems.append(f"{row.text!r}: needs an ingredient or a flag, not both")
        elif row.ingredient and row.ingredient not in ids:
            problems.append(f"{row.text!r}: unknown ingredient {row.ingredient!r}")
    return problems


def _check_synonyms(
    synonyms: list[Synonym], ingredients: list[Ingredient]
) -> list[str]:
    problems: list[str] = []
    ids = {row.id for row in ingredients}
    count = Counter(row.id for row in synonyms)
    for row in synonyms:
        if count[row.id] > 1:
            problems.append(f"{row.id}: has more than one synonym row")
        for each in (row.id, row.same_as):
            if each not in ids:
                problems.append(f"{row.id}: unknown ingredient {each!r}")
        # The current name is one step away, never two.
        if row.same_as in count:
            problems.append(f"{row.id}: leads to {row.same_as!r}, another synonym")
        if row.basis not in BASES:
            problems.append(f"{row.id}: unknown basis {row.basis!r}")
        if not row.evidence:
            problems.append(f"{row.id}: gives no evidence")
    return problems


def _check_names(
    names: list[Name], synonyms: list[Synonym], ingredients: list[Ingredient]
) -> list[str]:
    problems: list[str] = []
    ids = {row.id for row in ingredients}
    old = {row.id for row in synonyms}
    count = Counter(row.id for row in names)
    for row in names:
        if count[row.id] > 1:
            problems.append(f"{row.id}: has more than one name")
        if row.id not in ids:
            problems.append(f"{row.name!r}: unknown ingredient {row.id!r}")
        if row.id in old:
            problems.append(f"{row.id}: is a synonym, so its name is the CUM's")
        if row.source not in NAME_SOURCES:
            problems.append(f"{row.id}: unknown source {row.source!r}")
    return problems


def _check_codes(codes: list[Code], ingredients: list[Ingredient]) -> list[str]:
    problems: list[str] = []
    wanted = {row.id for row in ingredients if not row.same_as}
    count = Counter(row.id for row in codes)
    problems.extend(
        f"{each}: has {count[each]} rows of codes, not one"
        for each in sorted(wanted)
        if count[each] != 1
    )
    for row in codes:
        if row.id not in wanted:
            problems.append(f"{row.id!r}: has a code but is not a current ingredient")
        if row.reviewed not in REVIEWED:
            problems.append(f"{row.id}: the review of the code should be yes or no")
        if not row.unii:
            if row.reason not in CODE_REASONS:
                problems.append(f"{row.id}: unknown reason {row.reason!r} for no UNII")
            if row.parent_unii or row.basis or row.evidence:
                problems.append(
                    f"{row.id}: says things of a UNII that it does not have"
                )
            continue
        for unii in filter(None, (row.unii, row.parent_unii)):
            if not unii_is_well_formed(unii):
                problems.append(f"{row.id}: {unii!r} is not a UNII")
        if row.reason:
            problems.append(f"{row.id}: has a UNII and a reason for none")
        if row.basis not in CODE_BASES:
            problems.append(f"{row.id}: unknown basis {row.basis!r} of the code")
        if bool(row.evidence) == (row.basis == "translated_name"):
            problems.append(
                f"{row.id}: the evidence does not fit the basis of the code"
            )
    return problems

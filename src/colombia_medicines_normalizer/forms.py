"""One list of dosage forms, built from INVIMA's and the FDA's.

Two files make the list:

- `dosage_forms.csv` has one row per form: its name in Spanish, the sources
  that list it, its code in Circular 420 and how it relates to the FDA's
  terms. Every FDA term is the exact match of one form; forms that only the
  FDA has carry a Spanish name translated from the FDA term.
  The drops are the one exception: no list of forms has them alone, and they come
  from the names of the products in the CUM.
- `dosage_form_variants.csv` has each text that INVIMA writes for a form, in
  the CUM and in Circular 420, with the form it leads to.

`check` lists every rule the two files break against the source lists.
"""

import csv
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

from colombia_medicines_normalizer import sources
from colombia_medicines_normalizer.sources import (
    CumForm,
    FdaForm,
    InvimaCode,
    InvimaForm,
)

DEFAULT_DIR = Path(__file__).parent / "data" / "forms"
FORMS = "dosage_forms.csv"
VARIANTS = "dosage_form_variants.csv"
# The sources of a form, in the order `sources` lists them.
SOURCES = ("cum", "circular_420", "fda", "cum_names")
RELATIONS = ("exact", "fda_broader", "fda_narrower", "none")
VARIANT_SOURCES = {
    "cum": "cum",
    "circular_420_vocabulary": "circular_420",
    "circular_420_codes": "circular_420",
}
FLAGS = ("", "typo", "synonym", "generic", "groups")
REVIEWED = ("yes", "no")
ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


class FormsError(Exception):
    """A file of the list does not have the expected columns."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = tuple(problems)


@dataclass(frozen=True)
class Form:
    """A dosage form of the list.

    `fda_codes` holds the NCI codes separated by spaces, and `fda_terms`
    their terms in the same order, separated by "; ".
    """

    id: str
    name: str
    name_source: str
    sources: str
    circular_420_code: str
    fda_codes: str
    fda_terms: str
    fda_relation: str
    note: str
    reviewed: str


@dataclass(frozen=True)
class Variant:
    """A text that a source writes for a form, and the form it leads to.

    `form` is empty only for a text that names several forms and no form of
    the list covers them all.
    """

    text: str
    source: str
    form: str
    flag: str
    note: str
    reviewed: str


FILES: dict[str, type] = {FORMS: Form, VARIANTS: Variant}


def key(text: str) -> str:
    """The text without case, accents, extra spaces or a final period."""
    decomposed = unicodedata.normalize("NFKD", text)
    letters = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(letters.upper().split()).removesuffix(".").strip()


def read(folder: Path = DEFAULT_DIR) -> tuple[list[Form], list[Variant]]:
    """Read the forms and their variants. Raises `FormsError`."""
    return _read(folder, FORMS, Form), _read(folder, VARIANTS, Variant)


def check(
    folder: Path = DEFAULT_DIR, source_dir: Path = sources.DEFAULT_DEST
) -> list[str]:
    """Every rule the list in `folder` breaks; empty if it breaks none."""
    forms, variants = read(folder)
    cum: list[CumForm] = sources.read_list(source_dir, "cum_dosage_forms.csv")
    vocabulary: list[InvimaForm] = sources.read_list(
        source_dir, "invima_circular_420_vocabulary.csv"
    )
    codes: list[InvimaCode] = sources.read_list(
        source_dir, "invima_circular_420_codes.csv"
    )
    fda: list[FdaForm] = sources.read_list(source_dir, "fda_dosage_forms.csv")
    texts = {
        "cum": [row.form for row in cum],
        "circular_420_vocabulary": [row.name for row in vocabulary],
        "circular_420_codes": [row.name for row in codes],
    }
    code_of = {row.name: row.code for row in codes}
    terms = {row.code: row.nci_term or row.fda_page_term for row in fda}
    return [
        *_check_forms(forms, set(code_of.values()), terms),
        *_check_variants(variants, forms, texts),
        *_check_sources(forms, variants),
        *_check_codes(forms, variants, code_of),
    ]


def _read(folder: Path, name: str, kind: type) -> list[Any]:
    columns = [field.name for field in fields(kind)]
    with (folder / name).open(encoding="utf-8", newline="") as file:
        rows = csv.reader(file)
        if next(rows, []) != columns:
            raise FormsError([f"{name}: the columns should be {', '.join(columns)}"])
        return [kind(*row) for row in rows]


def _check_forms(
    forms: list[Form], circular_420_codes: set[str], terms: dict[str, str]
) -> list[str]:
    problems: list[str] = []
    seen_ids: set[str] = set()
    seen_names: set[str] = set()
    exact: dict[str, list[str]] = defaultdict(list)
    for form in forms:
        name = form.id
        if not ID.fullmatch(form.id):
            problems.append(
                f"{form.id!r}: the id should be lowercase words joined by hyphens"
            )
        if form.id in seen_ids:
            problems.append(f"{name}: the id is repeated")
        if form.name in seen_names:
            problems.append(f"{name}: the name {form.name!r} is repeated")
        seen_ids.add(form.id)
        seen_names.add(form.name)
        if form.name_source not in SOURCES:
            problems.append(f"{name}: unknown name_source {form.name_source!r}")
        if form.reviewed not in REVIEWED:
            problems.append(
                f"{name}: reviewed should be yes or no, not {form.reviewed!r}"
            )
        if form.circular_420_code and form.circular_420_code not in circular_420_codes:
            problems.append(
                f"{name}: {form.circular_420_code!r} is not a code of Circular 420"
            )
        codes = form.fda_codes.split()
        problems.extend(f"{name}: {problem}" for problem in _relation(form, codes))
        unknown = [code for code in codes if code not in terms]
        problems.extend(f"{name}: {code} is not an FDA dosage form" for code in unknown)
        expected = "; ".join(terms[code] for code in codes if code in terms)
        if not unknown and form.fda_terms != expected:
            problems.append(f"{name}: fda_terms should be {expected!r}")
        if form.fda_relation == "exact":
            for code in codes:
                exact[code].append(form.id)
    for code, term in terms.items():
        if not exact[code]:
            problems.append(f"{code} {term}: no form matches it exactly")
        elif len(exact[code]) > 1:
            problems.append(
                f"{code} {term}: several forms match it exactly: "
                + ", ".join(sorted(exact[code]))
            )
    return problems


def _relation(form: Form, codes: list[str]) -> list[str]:
    relation = form.fda_relation
    if relation not in RELATIONS:
        return [f"unknown fda_relation {relation!r}"]
    if relation in ("exact", "fda_broader") and len(codes) != 1:
        return [f"{relation} needs one FDA code, not {len(codes)}"]
    if relation == "fda_narrower" and not codes:
        return ["fda_narrower needs at least one FDA code"]
    if relation == "none" and codes:
        return ["none takes no FDA code"]
    return []


def _check_variants(
    variants: list[Variant], forms: list[Form], texts: dict[str, list[str]]
) -> list[str]:
    problems: list[str] = []
    ids = {form.id for form in forms}
    count: dict[tuple[str, str], int] = defaultdict(int)
    leads: dict[str, set[str]] = defaultdict(set)
    for variant in variants:
        name = f"{variant.source} {variant.text!r}"
        count[variant.source, variant.text] += 1
        if variant.source not in VARIANT_SOURCES:
            problems.append(f"{name}: unknown source {variant.source!r}")
        if variant.flag not in FLAGS:
            problems.append(f"{name}: unknown flag {variant.flag!r}")
        if variant.reviewed not in REVIEWED:
            problems.append(
                f"{name}: reviewed should be yes or no, not {variant.reviewed!r}"
            )
        if not variant.form:
            if variant.flag != "groups":
                problems.append(
                    f"{name}: no form; only a text flagged groups may have none"
                )
        elif variant.form not in ids:
            problems.append(f"{name}: unknown form {variant.form!r}")
        else:
            leads[key(variant.text)].add(variant.form)
    for source, listed in texts.items():
        for text in listed:
            found = count.get((source, text), 0)
            if not found:
                problems.append(
                    f"{source} {text!r}: no variant for this text of the source"
                )
            elif found > 1:
                problems.append(f"{source} {text!r}: the text has {found} variants")
    for source, text in count:
        if source in texts and text not in texts[source]:
            problems.append(f"{source} {text!r}: the source no longer has this text")
    for text_key, targets in leads.items():
        if len(targets) > 1:
            problems.append(
                f"{text_key!r}: texts that read the same lead to different forms: "
                + ", ".join(sorted(targets))
            )
    return problems


def _check_sources(forms: list[Form], variants: list[Variant]) -> list[str]:
    listed: dict[str, set[str]] = defaultdict(set)
    for variant in variants:
        if variant.source in VARIANT_SOURCES:
            listed[variant.form].add(VARIANT_SOURCES[variant.source])
    problems: list[str] = []
    for form in forms:
        found = set(listed[form.id])
        if form.fda_relation == "exact":
            found.add("fda")
        if form.sources == "cum_names":
            found.add("cum_names")
            if not form.note:
                problems.append(
                    f"{form.id}: a form that only the names of products say "
                    "needs a note"
                )
        expected = "+".join(source for source in SOURCES if source in found)
        if not expected:
            problems.append(f"{form.id}: no source lists this form")
        elif form.sources != expected:
            problems.append(f"{form.id}: sources should be {expected!r}")
        if form.name_source in SOURCES and form.name_source not in found:
            problems.append(
                f"{form.id}: the name comes from {form.name_source}, "
                "which does not list this form"
            )
    return problems


def _check_codes(
    forms: list[Form], variants: list[Variant], code_of: dict[str, str]
) -> list[str]:
    by_id = {form.id: form for form in forms}
    problems: list[str] = []
    for variant in variants:
        form = by_id.get(variant.form)
        code = code_of.get(variant.text)
        if variant.source != "circular_420_codes" or form is None or code is None:
            continue
        if form.circular_420_code != code:
            problems.append(
                f"{form.id}: circular_420_code should be {code}, "
                f"as for {variant.text!r}"
            )
    return problems

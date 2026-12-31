"""Reads the description of a medicine: its ingredients, strengths and dosage form.

`normalize("NORVAS ® 10 MG TABLETAS")` gives amlodipine, 10 mg and "Tableta". Each datum
says the words it was read from. An ingredient says too whether the text names it
(`written`) or only its brand does (`brand`), because a brand can have another
ingredient in another product. What is not in the text, or can be read in two ways,
stays empty with the reason: nothing is guessed.

The rules look the words up in the lists of the package. `Lists.load(held_out=False)`
leaves out what only the registrations held out have, to measure on texts never seen.
"""

import re
from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cache

from colombia_medicines_normalizer import (
    brands,
    forms,
    ingredients,
    pairing,
    sources,
    strengths,
)
from colombia_medicines_normalizer.brand_rules import COMMON, COMPANIES, FORMS
from colombia_medicines_normalizer.form_rules import Reader as FormReader
from colombia_medicines_normalizer.form_rules import apart
from colombia_medicines_normalizer.ingredient_rules import (
    CATIONS,
    METAL_ADJECTIVES,
    METALS,
    QUALITY,
    SALT_SYNONYMS,
    SALTS,
    Split,
    one_letter,
    plain,
    squash,
    vocabulary,
)
from colombia_medicines_normalizer.ingredient_rules import Reader as TextReader
from colombia_medicines_normalizer.pairing import Place
from colombia_medicines_normalizer.strengths import Strength, spaced

WRITTEN = "written"
BRAND = "brand"
# The longest name of the list, in words, that is looked for in a text.
LONGEST = 9
SALT_WORDS = SALTS | CATIONS | frozenset(SALT_SYNONYMS)
# What is next to an ingredient and says nothing else of the medicine.
WATERS = re.compile(
    r"(?:MONO|DI|TRI|TETRA|PENTA|HEXA|HEPTA|SESQUI|HEMI)?HIDRAT(?:O|AD[OA])|ANHIDR[OA]|"
    r"BASE|"
    r"ACIDO|MICRONIZAD[OA]|RACEMIC[OA]|SODIO|POTASIO|CALCIO|MAGNESIO"
)
# A text of a raw material: a substance and what it is equivalent to.
EQUIVALENT = re.compile(r"E[QC]\w{0,3}VAL\w*|\bEQUIV\w*|\bEUIVALENTES?\b")
# Where the name after an equivalence ends.
ITS_END = re.compile(r"[()*;]|\. (?=[A-Z])|\bCOMPONENTES\b")
# An element after an equivalence is only a part of what goes before, and so are these.
PARTS = METALS | frozenset(
    "FOSFORO CLORO FLUOR NITROGENO CLORURO FLUORURO MOLIBDENO ANTIMONIO "  # noqa: SIM905
    "PROTEINA AMILASA BURROW".split()
)
# What a raw material can have in its name besides what it is.
PREPARED = frozenset(
    "BETACICLODEXTRINA PRENSADO COMPLEJO RESINATO SOLUCION".split()  # noqa: SIM905
)
# A name that says more than any part of it.
MADE_WITH = re.compile(r"(?:EXTRACTO|TINTURA|ACEITE|COMPLEJO)\b")
# From here on, the substances are the taste, what the medicine is mixed in or a
# warning.
NOT_ITS_OWN = re.compile(
    r"\b(?:SABOR(?:ES)?|SIN(?!-)|LIBRE DE|NO CONTIENE|BAJO)\b[^+(),;]*|"
    r"\bEN AGUA\b[^+(),;\d]*|"
    r"(?<=\d ML )DE (?:SODIO CLORURO|CLORURO DE SODIO|DEXTROSA|GLUCOSA)\b"
    r"[^+(),;\d]*(?:\d[\d.,]* ?%)?|"
    r"(?<!DEXTROSA )(?<!GLUCOSA )(?<!\d% )EN (?=(?:SOLUCION (?:DE )?)?"
    r"(?:AGUA|DEXTROSA|GLUCOSA|CLORURO DE SODIO|SODIO CLORURO|"
    r"LACTATO|SOLUCION SALINA))[^+(),;\d]*(?:\d[\d.,]* ?%)?"
)
# Names of the list that are also common words, or only half of a name.
NOT_ALONE = frozenset(
    """
    AGUA AIRE AZUCAR FIBRA GRASA VITAMINA UNA COL SEN SENA SENNA ANATO KELP PELLES
    BURROW VITAMINAS EXTRACTO ACEITE CARBON CLORO MIEL PROTEINA PROTEINAS ANTIGENO
    ALCOHOL FECULA ALMIDON CAUCHO MINERALES AMINOACIDOS ELECTROLITOS ENZIMAS LEVADURA
    BASE LACTOSA SACAROSA GELATINA TALCO MAGNESIA
    """.split()  # noqa: SIM905
)
# The words of `CATIONS` that are the ingredient when a text starts with them.
FIRST_TOO = frozenset({"PROCAINA"})
# How an English name is written in Spanish, before its ending.
IN_SPANISH = (("TH", "T"), ("PH", "F"), ("CHL", "CL"), ("CHO", "CO"), ("Y", "I"))
# A word with fewer letters than these is not taken for a misspelling.
LONG = 8
ISOTOPE = re.compile(r"131 ?I\b|\b(?:I|IODO|YODO) ?-? ?131\b")
MARKED = re.compile(r"([^\W\d_]+) ?(?:®|™|\((?:R|TM|MR)\))", re.IGNORECASE)
# Common names that the list has only by their chemical name.
ALSO = {"AGUAOXIGENADA": "peroxido-de-hidrogeno"}
WORD = re.compile(
    r"[A-Z][A-Z']*(?:-?\d+(?![\d.,]))?[A-Z]?(?:-[A-Z0-9]+)*|"
    r"\d[\d.,]*(?:-[A-Z]+)*|[+/(),;.%]"
)
# What is joined to a name or to an amount and is not a substance: "MG / DOSIS".
NOT_A_SUBSTANCE = frozenset(
    "DOSIS HORA HORAS CADA USP UNIDAD UNIDADES CAJA CEPA".split()  # noqa: SIM905
)
SIGNS = frozenset("+/(),;.%")
SMALL = frozenset(
    "DE DEL Y CON EN LA EL LAS LOS A O POR X PARA MAS".split()  # noqa: SIM905
)


@dataclass(frozen=True)
class Component:
    """An active ingredient of the text with its strength.

    `ingredient` is an id of the list of ingredients, and `name` its name there. `found`
    is `written` when the text names it and `brand` when only the brand says it; both
    are empty for an amount that the text gives without saying what it is of. The units
    are UCUM codes. `reference_amount` is the amount after "equivalente a", in a text of
    a raw material.
    """

    ingredient: str = ""
    name: str = ""
    found: str = ""
    ingredient_text: str = ""
    amount: str = ""
    unit: str = ""
    per_amount: str = ""
    per_unit: str = ""
    reference_amount: str = ""
    reference_unit: str = ""
    strength_text: str = ""


@dataclass(frozen=True)
class Normalized:
    """What a description says.

    `missing` has, for each of `ingredient`, `strength` and `form` that is empty, why.
    """

    text: str
    components: tuple[Component, ...]
    form: str
    form_name: str
    form_text: str
    brand: str
    missing: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Lists:
    """What the rules know: names, brands, forms and the words of the CUM."""

    names: Mapping[str, str]
    shown: Mapping[str, str]
    texts: Mapping[str, str]
    flags: Mapping[str, str]
    brands: Mapping[str, tuple[frozenset[str], ...]]
    words: Mapping[str, int]
    forms: tuple[forms.Form, ...]

    @staticmethod
    def load(*, held_out: bool = True) -> "Lists":
        """The lists of the package, with or without what only held-out rows have."""
        listed, variants, overrides = ingredients.read()
        texts: list[sources.CumIngredient] = sources.read_list(
            sources.DEFAULT_DEST, "cum_ingredients.csv"
        )
        variants = [row for row in variants if held_out or row.split == "train"]
        used = {row.ingredient for row in variants}
        current = ingredients.current(listed)
        listed = [row for row in listed if row.id in used]
        names = {squash(row.name): row.id for row in listed}
        names |= {squash(row.id): row.id for row in listed}
        names |= {name: id for name, id in ALSO.items() if id in used}
        for each in overrides:
            if each.scope == "name" and each.ingredient in used:
                names.setdefault(squash(each.text), each.ingredient)
        flags = {
            squash(each.text): each.flag
            for each in overrides
            if each.scope == "name" and not each.ingredient
        }
        return Lists(
            names={name: current.get(id, id) for name, id in names.items()},
            shown={row.id: row.name for row in ingredients.read()[0]},
            texts={
                squash(row.text): current.get(row.ingredient, row.ingredient)
                for row in variants
            },
            flags=flags,
            brands=_brands(
                row for row in brands.read()[0] if held_out or row.split == "train"
            ),
            words=vocabulary(
                (row.text, row.registrations - row.held_out_registrations)
                for row in texts
            ),
            forms=tuple(forms.read()[0]),
        )


def _brands(rows: Iterable[brands.Brand]) -> dict[str, tuple[frozenset[str], ...]]:
    """The sets of ingredients of each brand. With more than one, it is ambiguous."""
    found: dict[str, set[frozenset[str]]] = defaultdict(set)
    for row in rows:
        whole = row.flag != "incomplete"
        ids = frozenset(row.ingredients.split("+")) if whole else frozenset[str]()
        found[squash(row.brand)].add(ids)
    return {brand: tuple(sorted(sets, key=sorted)) for brand, sets in found.items()}


@dataclass(frozen=True)
class _Name:
    """A piece of a text that names an ingredient."""

    id: str
    text: str
    start: int
    end: int
    found: str = WRITTEN


@dataclass(frozen=True)
class _Word:
    text: str
    start: int
    end: int


class Normalizer:
    """Reads descriptions with some lists."""

    def __init__(self, lists: Lists) -> None:
        self.lists = lists
        self._forms = FormReader(lists.forms)
        self._form_names = {form.id: form.name for form in lists.forms}
        self._reader = TextReader(lists.words)
        self._brand_words = {brand for brand in lists.brands if len(brand) > 3}
        self._other_words = (
            FORMS | COMMON | COMPANIES | SALT_WORDS | SMALL | NOT_A_SUBSTANCE
        ) | {word for form in lists.forms for word in plain(form.name).split()}
        self._long_names: dict[tuple[str, int], list[str]] = defaultdict(list)
        for name in lists.names:
            if len(name) >= LONG - 1 and name.isalpha():
                self._long_names[name[0], len(name)].append(name)

    def normalize(self, text: str) -> Normalized:
        """What a description says, with the reason of each datum that is missing."""
        clean = re.sub(r"[A-Z]{10,}", self._unglued, apart(spaced(text)))
        clean = re.sub(r"[A-Z]+(?:-[A-Z]{4,})+", self._split, clean)
        if EQUIVALENT.search(clean):
            return self._raw_material(text, clean)
        marked = frozenset(plain(each) for each in MARKED.findall(text))
        return self._product(text, clean, marked)

    # A text of a raw material ------------------------------------------------------

    def _raw_material(self, text: str, clean: str) -> Normalized:
        """ "BESILATO DE AMLODIPINO 6.94 MG EQUIVALENTE A AMLODIPINO"."""
        match = EQUIVALENT.search(clean)
        assert match
        left, right = clean[: match.start()], clean[match.end() :]
        id, name, flag = self._substance(text)
        after_id = "" if flag else self._reference(right)
        if after_id and self._known_by(after_id, id, id and self.lists.shown[id]):
            id, name = after_id, ""
        before = strengths.find(left, raw=True)[:1]
        after = strengths.find(right, raw=True)[:1]
        if not after and (last := strengths.last_number(right)):
            after = [last]
        form = self._forms.read(clean)
        if flag or not (id or name or before or after):
            component = Component()
        else:
            component = Component(
                ingredient=id,
                name=self.lists.shown.get(id, name),
                found=WRITTEN if id or name else "",
                ingredient_text=plain(text) if id or name else "",
                strength_text=" = ".join(each.text for each in (*before, *after)),
            )
        for each in before:
            component = replace(component, amount=each.amount, unit=each.unit)
        for each in after:
            component = replace(
                component, reference_amount=each.amount, reference_unit=each.unit
            )
        empty = component == Component()
        missing = {}
        if not component.found:
            missing["ingredient"] = flag or "not_written"
        if not (before or after):
            missing["strength"] = "not_written"
        if not form.form:
            missing["form"] = form.reason
        return Normalized(
            text=text,
            components=() if empty else (component,),
            form=form.form,
            form_name=self._form_names.get(form.form, ""),
            form_text=form.text,
            brand="",
            missing=missing,
        )

    def _substance(self, text: str) -> tuple[str, str, str]:
        """The id, the name and the flag of what a text of the composition names."""
        known = self.lists.texts.get(squash(text))
        if known:
            return known, "", ""
        split: Split = self._reader.read(text)
        key = squash(split.name)
        if not key:
            return "", "", split.flag or "unclear"
        if flag := self.lists.flags.get(key):
            return "", "", flag
        id = self.lists.names.get(key, "")
        return id, "" if id else split.name.lower(), ""

    def _reference(self, right: str) -> str:
        """The ingredient that the text names after "equivalente a", if it is one."""
        right = ITS_END.split(right.strip(" :.("), maxsplit=1)[0]
        for piece in (right, re.sub(r"^A(?:DE )?(?=[A-Z]{4})", "", right)):
            split = self._reader.read(piece)
            if id := self.lists.names.get(squash(split.name), ""):
                return id
        return ""

    def _known_by(self, after: str, id: str, name: str) -> bool:
        """Whether a medicine is known by the name after the equivalence.

        It is not when that is only a part of what goes before, such as the iron of a
        salt or the plant of an extract, or when it says less, as vitamin D after D3.
        """
        said = plain(self.lists.shown[after])
        before = plain(name)
        if not id:
            return said not in PARTS
        if said in PARTS or (said.startswith("VITAMINA") and said != "VITAMINA E"):
            return False
        if before.endswith(said):
            return False  # "LEVOCLOPERASTINA" and "CLOPERASTINA".
        words, own = set(said.split()), set(before.replace("-", " ").split())
        if not {word for word in words & own if len(word) > 4}:
            return not MADE_WITH.match(before)
        return not own - words - SALT_WORDS - PREPARED

    # A name of a product -------------------------------------------------------------

    def _product(self, text: str, clean: str, marked: Collection[str]) -> Normalized:
        form = self._forms.read(clean)
        amounts = strengths.find(clean)
        hidden = NOT_ITS_OWN.sub(lambda match: " " * len(match[0]), clean)
        amounts = [
            each
            for each in amounts
            if hidden[each.start : each.end].strip()
            and not (not each.unit and self._of_a_name(clean[: each.end]))
        ]
        written, again = self._written(hidden, amounts, marked)
        brand, sets, reason = self._brand(hidden, amounts, written)
        more, reason = _through_brand(written, sets, reason, brand)
        names = [*written, *(self._of_brand(id, brand) for id in more)]
        owner = self._owners(names, again, amounts, hidden)
        components, unpaired = _paired(names, amounts, owner)
        missing: dict[str, str] = {}
        if not names:
            missing["ingredient"] = reason
        if not amounts:
            missing["strength"] = "not_written"
        elif unpaired:
            missing["strength"] = "not_paired"
        if not form.form:
            missing["form"] = form.reason
        return Normalized(
            text=text,
            components=tuple(self._shown(each) for each in components),
            form=form.form,
            form_name=self._form_names.get(form.form, ""),
            form_text=form.text,
            brand=brand,
            missing=missing,
        )

    def _owners(
        self,
        names: Sequence[_Name],
        again: Sequence[_Name],
        amounts: Sequence[Strength],
        text: str,
    ) -> dict[int, int]:
        """The number of the name that each amount is of, when the text says it.

        The brand does not say the order of its ingredients, so one known through it
        takes an amount only when there is one of each.
        """
        number = {each.id: index for index, each in enumerate(names)}
        written = [each for each in names if each.found == WRITTEN]
        if not written:
            return {0: 0} if len(names) == len(amounts) == 1 else {}
        return pairing.owners(
            [
                Place(number[each.id], each.start, each.end)
                for each in (*written, *again)
            ],
            amounts,
            text,
            more=len(written) < len(names),
            says=self._can_be_a_substance,
            brand=self._brand_words.__contains__,
        )

    def _can_be_a_substance(self, word: str) -> bool:
        return word not in self._other_words

    def _of_a_name(self, text: str) -> bool:
        """Whether the number that ends a text is part of a name: "DEXTRANO 70"."""
        return squash("".join(text.split()[-2:])) in self.lists.names

    def _shown(self, component: Component) -> Component:
        return replace(component, name=self.lists.shown.get(component.ingredient, ""))

    def _of_brand(self, id: str, brand: str) -> _Name:
        return _Name(id, brand, -1, -1, BRAND)

    def _written(
        self, text: str, amounts: Sequence[Strength], marked: Collection[str] = ()
    ) -> tuple[list[_Name], list[_Name]]:
        """The ingredients that a text names, in their order, and the ones said again.

        The words in `marked` have the sign of a brand.
        """
        words = _words(text, amounts)
        found: list[_Name] = []
        again: list[_Name] = []
        index = 0
        while index < len(words):
            name, taken = self._name_at(words, index)
            if not name and words[index].text not in marked:
                name, taken = self._misspelled(words[index]), 1
            if name and self._of_a_salt(name, words[max(index - 2, 0) : index]):
                name = None
            if name and found:
                name = self._same_salt(found[-1], name, words[index - 1].text)
            if name and ISOTOPE.search(text):
                shown = self.lists.shown.get(name.id, "")
                isotope = self.lists.names.get(squash(f"{shown} I 131"))
                name = replace(name, id=isotope or name.id)
            if name:
                known = {each.id for each in found}
                (again if name.id in known else found).append(name)
            index += max(taken, 1)
        return found, again

    def _misspelled(self, word: _Word) -> _Name | None:
        """The only name one letter away from a word, also from its Spanish spelling.

        "PIROXICAN" is piroxicam and "HALOTHANE" halotano. A known brand is not.
        """
        text = word.text
        if len(text) < LONG or not text.isalpha() or text in self._brand_words:
            return None
        if text in FORMS | COMMON | COMPANIES | SALT_WORDS:
            return None
        spelled = text
        for english, spanish in IN_SPANISH:
            spelled = spelled.replace(english, spanish)
        if spelled.startswith("STR"):
            spelled = "E" + spelled
        ids = {
            self.lists.names[name]
            for length in range(len(spelled) - 1, len(spelled) + 2)
            for name in self._long_names.get((spelled[0], length), ())
            if name == spelled or one_letter(name, spelled)
        } - {""}
        if len(ids) != 1:
            return None
        return _Name(ids.pop(), text, word.start, word.end)

    def _of_a_salt(self, name: _Name, before: Sequence[_Word]) -> bool:
        """Whether a metal is part of a salt with no name: "FOSFATOS DE POTASIO"."""
        texts = [each.text for each in before]
        return (
            name.text in METALS
            and texts[1:] == ["DE"]
            and texts[0].removesuffix("S") in SALTS
        )

    def _same_salt(self, last: _Name, name: _Name, between: str) -> _Name:
        """ "HIDROXIDO DE ALUMINIO Y MAGNESIO": the second one is a hydroxide too."""
        parts = last.text.split(" DE ")
        if (
            between in ("Y", "/", "+", "MAS")
            and len(parts) == 2
            and name.text in METALS
        ):
            id = self.lists.names.get(squash(f"{parts[0]} DE {name.text}"), "")
            return replace(name, id=id) if id and parts[1] in METALS else name
        return name

    def _unglued(self, match: re.Match[str]) -> str:
        """The words of "CETIRIZINADICLORHIDRATO", or the word as it is."""
        word = match[0]
        if squash(word) in self.lists.names or squash(word) in self._brand_words:
            return word
        for length in range(len(word) - 3, 3, -1):
            if word[:length] in self._brand_words and word[length:] in FORMS:
                return f"{word[:length]} {word[length:]}"
        for length in range(len(word) - 2, 6, -1):
            if squash(word[:length]) in self.lists.names and (
                word[length:] in COMPANIES | FORMS | SALT_WORDS
            ):
                return f"{word[:length]} {word[length:]}"
        return self._reader._parts(word)

    def _split(self, match: re.Match[str]) -> str:
        """The two words of "HELIO-OXIGENO", or the text as it is when it is a name.

        What goes before a hyphen can be shorter when a name goes after it, as in
        "RN-ACETILCISTEINA".
        """
        known = squash(match[0])
        if known in self.lists.names or known in self._brand_words:
            return match[0]
        first, *rest = match[0].split("-")
        if len(first) < 4 and rest[-1] not in self.lists.names.keys() | FORMS:
            return match[0]
        return match[0].replace("-", " ")

    def _name_at(self, words: Sequence[_Word], index: int) -> tuple[_Name | None, int]:
        """The longest name that starts at a word, and how many words it takes."""
        run: list[_Word] = []
        for word in words[index : index + LONGEST]:
            if word.text in SIGNS or word.text in FORMS - {"SUERO", "ACEITE", "TALCO"}:
                break
            run.append(word)
        for length in range(len(run), 0, -1):
            piece = run[:length]
            if self._cuts(run, length):
                continue  # "TEOFILINA CLORURO" of "TEOFILINA CLORURO DE AMONIO".
            if id := self._id(piece, first=index == 0):
                start, end = piece[0].start, piece[-1].end
                text = " ".join(each.text for each in piece)
                after = length
                while after < len(run) and self._beside(run, after):
                    after += 1
                return _Name(id, text, start, end), after
        return None, 0

    def _cuts(self, run: Sequence[_Word], length: int) -> bool:
        """Whether the first words of a run hold only the start of another name."""
        texts = [each.text for each in run]
        return any(
            squash("".join(texts[start:end])) in self.lists.names
            for start in range(1, length)
            for end in range(length + 1, min(len(run), length + 3) + 1)
        )

    def _beside(self, run: Sequence[_Word], index: int) -> bool:
        """Whether a word after a name is its salt or its water, and starts no name."""
        texts = [each.text for each in run[index:]]
        return (texts[0] in SALT_WORDS or bool(WATERS.fullmatch(texts[0]))) and not any(
            squash("".join(texts[:length])) in self.lists.names for length in (2, 3, 4)
        )

    def _id(self, piece: Sequence[_Word], *, first: bool) -> str:
        """The ingredient that some words name, or an empty text."""
        texts = [each.text for each in piece]
        joined = squash("".join(texts))
        if texts[0] in SMALL or (
            texts[-1] in SMALL and texts[-2:-1] not in (["VITAMINA"], ["TIPO"])
        ):
            return ""
        if len(texts) == 1 and (
            (texts[0] in NOT_ALONE and not (first and texts[0] == "AGUA"))
            or (len(joined) < 4 and joined != "BCG")
            or (texts[0] in SALT_WORDS and not (first and texts[0] in FIRST_TOO))
        ):
            return ""
        if id := self.lists.names.get(joined, ""):
            return id
        if len(texts) == 2 and texts[1] == "ACIDO":
            return self.lists.names.get(squash("ACIDO" + texts[0]), "")
        if any(
            squash("".join(texts[start:])) in self.lists.names
            for start in range(1, len(texts) - 1)
        ):
            return ""  # Two names, one after the other.
        spelled = [
            self._spelled(each, first=first and not n) for n, each in enumerate(texts)
        ]
        return self._without_salt(spelled) or (
            self._without_salt(texts) if spelled != texts else ""
        )

    def _without_salt(self, texts: Sequence[str]) -> str:
        """The ingredient of "SODIO CLORURO" or "CLORHIDRATO DE TRAMADOL"."""
        name, _ = self._reader._without_salt(QUALITY.sub(" ", " ".join(texts)))
        if not name or name in SALT_WORDS | NOT_ALONE | METAL_ADJECTIVES:
            return ""
        usual = self._reader._usual(name)
        return self.lists.names.get(squash(usual)) or self.lists.names.get(
            squash(name), ""
        )

    def _spelled(self, word: str, *, first: bool) -> str:
        """A word in Spanish and well spelled, when it is not the one of a brand."""
        if len(word) < 7 or squash(word) in self.lists.names:
            return word
        if squash(word) in self._brand_words:
            return word
        spanish = re.sub(r"[A-Z]{5,}", self._reader._in_spanish, word)
        if spanish != word or first:
            return spanish
        return self._reader._correct(word)

    def _brand(
        self, text: str, amounts: Sequence[Strength], written: Collection[_Name]
    ) -> tuple[str, tuple[frozenset[str], ...], str]:
        """The brand of a name, its sets of ingredients and why it says none."""
        words = [
            word
            for word in _words(text, amounts)
            if not any(name.start <= word.start < name.end for name in written)
        ]
        run: list[_Word] = []
        for word in words:
            if word.text in SIGNS or word.text in FORMS or word.text[0].isdigit():
                if run:
                    break
                continue
            if not run and word.text in COMMON | COMPANIES | SALT_WORDS:
                continue
            run.append(word)
        while run and run[-1].text in COMPANIES:
            run.pop()
        if not run:
            return "", (), "not_written"
        for length in range(len(run), 0, -1):
            brand = " ".join(word.text for word in run[:length])
            sets = self.lists.brands.get(squash(brand))
            if sets is None:
                continue
            if any(_tells_apart(word.text) for word in run[length:]):
                break
            return brand, sets, "ambiguous_brand"
        return "", (), "unknown_brand"


def _tells_apart(word: str) -> bool:
    """Whether a word after a brand may say that it is another product: "PLUS"."""
    return word not in COMPANIES and word not in (
        *("DE", "LA", "EL", "CON", "EN", "AL", "X", "POR", "PARA", "LIQUIDO"),
        *("TM", "MR"),
    )


def _through_brand(
    written: Sequence[_Name],
    sets: Sequence[frozenset[str]],
    reason: str,
    brand: str,
) -> tuple[list[str], str]:
    """The ingredients that the brand adds to the written ones."""
    ids = {each.id for each in written}
    fit = [each for each in sets if each and ids <= each]
    if not brand or len(sets) != len(fit) or len(fit) != 1:
        if len(fit) == 1 and ids:
            return sorted(fit[0] - ids), ""
        return [], reason
    return sorted(fit[0] - ids), ""


def _words(text: str, amounts: Sequence[Strength]) -> list[_Word]:
    """The words and signs of a text, without the ones of its amounts."""
    for each in amounts:
        blank = "%" + " " * (each.end - each.start - 1)
        text = text[: each.start] + blank + text[each.end :]
    return [
        _Word(match[0], match.start(), match.end()) for match in WORD.finditer(text)
    ]


def _paired(
    names: Sequence[_Name], amounts: Sequence[Strength], owner: Mapping[int, int]
) -> tuple[list[Component], bool]:
    """Each ingredient with its strength, and whether some strength has none.

    `owner` has the number of the name that each amount is of.
    """
    of = {name: number for number, name in owner.items()}
    components = [
        _component(name, amounts[of[index]] if index in of else None)
        for index, name in enumerate(names)
    ]
    alone = [each for number, each in enumerate(amounts) if number not in owner]
    components.extend(_component(None, each) for each in alone)
    return components, bool(names and alone)


def _component(name: _Name | None, amount: Strength | None) -> Component:
    made = Component()
    if name:
        made = replace(
            made, ingredient=name.id, found=name.found, ingredient_text=name.text
        )
    if amount:
        made = replace(
            made,
            amount=amount.amount,
            unit=amount.unit,
            per_amount=amount.per_amount,
            per_unit=amount.per_unit,
            strength_text=amount.text,
        )
    return made


@cache
def _default() -> Normalizer:
    return Normalizer(Lists.load())


def normalize(text: str) -> Normalized:
    """What a description says, with the whole lists of the package."""
    return _default().normalize(text)

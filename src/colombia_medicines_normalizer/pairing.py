"""Says whose is each amount of a name of a product.

`owners` gives the amounts that have an owner. In "CODEINA + CAFEINA 8 MG + 65 MG" there
are two places and two amounts, and they go in their order. A substance that the lists
do not have takes its place too: in "XQZWINA 500 MG + CODEINA 8 MG" the 500 mg are of
the first one, and nobody says which it is.

An amount that can be of more than one substance has no owner, such as the 3 g that a
mixture has in all in "AMPICILINA + SULBACTAM 3 G".
"""

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from colombia_medicines_normalizer.strengths import TOGETHER, Strength

# What joins two substances, once it is not part of a name nor of an amount.
JOINS = "+/;"
JOINING_WORDS = re.compile(r"\b(?:Y|MAS)\b")
# "C/U" is one word, and its slash joins nothing.
ONE_LETTER = re.compile(r"(?<=\b[A-Z])/(?=[A-Z]\b)")
PIECE = re.compile(r"[^+/;()]+")
WORD = re.compile(r"[A-Z][A-Z-]{2,}")
# Between an amount and a name, what says that the amount is of what goes before.
APART = re.compile(r"[+/;]|\b(?:Y|MAS|CON)\b")
BETWEEN = re.compile(rf"{APART.pattern}|-")
# Between two names of one substance: "ZINC (COMO SULFATO DE ZINC 37 MG)".
SAME = re.compile(r"\(|\bCOMO\b")
# A ratio after a name, "EPINEFRINA 1:200.000", is how much there is of it.
RATIO = re.compile(r" ?(?:AL )?1 ?[:.] ?\d[\d. ]*000\b")


@dataclass(frozen=True)
class Place:
    """Where a substance is in the text, with its number among the known names.

    `name` is -1 for a substance that is not known.
    """

    name: int
    start: int
    end: int


def owners(
    known: Sequence[Place],
    amounts: Sequence[Strength],
    text: str,
    *,
    more: bool,
    says: Callable[[str], bool],
    brand: Callable[[str], bool],
) -> dict[int, int]:
    """The number of the name that each amount is of, by the number of the amount.

    `known` can have a name more than once. `more` is whether the medicine has other
    ingredients that the text does not name. `says` tells the words that can be a
    substance from the ones of forms, companies and packs, and `brand` a known brand.
    """
    places = _once(_every(known, amounts, text, says), amounts, text)
    if len(places) == len(amounts) == 1:
        (place,), (amount,) = places, amounts
        of_another = amount.start < place.start and (
            more
            or APART.search(text[amount.end : place.start])
            or RATIO.match(text, place.end)
        )
        return {} if of_another else {0: place.name}
    if len(places) == len(amounts) and not more and _in_order(places, amounts, text):
        return _known(zip(range(len(amounts)), places, strict=True))
    groups = _groups(places, amounts)
    # With one amount for the whole text, "A + B 3 G", it can be of all of them. In
    # "A (B 3 G)" and "A COMO B 3 G" the second name only says the first one again.
    of_all = len(groups) == len(amounts) == 1 and not SAME.search(
        text[places[-2].end : places[-1].start]
    )
    pairs: list[tuple[int, Place]] = []
    for group, numbers in groups:
        if len(group) == len(numbers):
            pairs += zip(numbers, group, strict=True)
        elif len(numbers) == 1 and group and not of_all:
            pairs.append((numbers[0], group[-1]))
        elif len(group) == 1 and numbers:
            first, second = (amounts[number] for number in numbers[:2])
            between = text[first.end : second.start]
            # "8/65 MG" after one name are of two substances, and the other one can be
            # a word that goes before it.
            joined = not between.strip() or TOGETHER.fullmatch(between)
            before = WORD.findall(_without(text, known, amounts)[: group[0].start])
            other = more or any(says(word) and not brand(word) for word in before)
            if not (joined and other):
                pairs.append((numbers[0], group[0]))
    return _known(pairs)


def _in_order(places: Sequence[Place], amounts: Sequence[Strength], text: str) -> bool:
    """Whether the first amount can be of the first substance, and so on.

    An amount can go before its substance, as in "8 MG CODEINA", but not with a sign or
    a word between them, unless all the amounts go first.
    """
    if amounts[-1].start < places[0].start:
        return True
    return not any(
        amount.start < place.start and BETWEEN.search(text[amount.end : place.start])
        for amount, place in zip(amounts, places, strict=True)
    )


def _known(pairs: Iterable[tuple[int, Place]]) -> dict[int, int]:
    return {number: place.name for number, place in pairs if place.name >= 0}


def _without(text: str, known: Sequence[Place], amounts: Sequence[Strength]) -> str:
    """The text with the names and the amounts blank, and each thing in its place."""
    spans = [(each.start, each.end) for each in known]
    spans += [(each.start, each.end) for each in amounts]
    for start, end in spans:
        text = text[:start] + "#" * (end - start) + text[end:]
    return text


def _every(
    known: Sequence[Place],
    amounts: Sequence[Strength],
    text: str,
    says: Callable[[str], bool],
) -> list[Place]:
    """The known names and, joined to them, the substances that are not known."""
    rest = _without(text, known, amounts)
    # The slash of "8/65 MG" joins two amounts and not what is around them.
    rest = re.sub(r"(?<=#) ?/ ?(?=#)", lambda match: "#" * len(match[0]), rest)
    rest = ONE_LETTER.sub("#", rest)
    rest = JOINING_WORDS.sub(lambda match: "+" + " " * (len(match[0]) - 1), rest)
    found = list(known)
    for piece in PIECE.finditer(rest):
        start, end = piece.span()
        joined = rest[max(start - 1, 0) : start] + rest[end : end + 1]
        if not set(joined) & set(JOINS):
            continue
        if any(start <= place.start < end for place in known):
            continue
        if _explains(rest, start, known):
            continue
        for word in WORD.finditer(rest, start, end):
            if says(word[0]):
                found.append(Place(-1, word.start(), word.end()))
                break
    return sorted(found, key=lambda place: place.start)


def _explains(text: str, at: int, known: Sequence[Place]) -> bool:
    """Whether a place is in brackets that say what a known name is.

    In "OMEGA 3 (EPA + DHA)" there is one substance, and two in "OSTEOFLEX (EPA + DHA)".
    """
    opens = text.rfind("(", 0, at)
    if opens < 0 or ")" in text[opens:at]:
        return False
    closes = text.find(")", at)
    until = closes if closes >= 0 else len(text)
    inside = any(opens < place.start < until for place in known)
    return not inside and any(place.end <= opens for place in known)


def _once(
    places: Sequence[Place], amounts: Sequence[Strength], text: str
) -> list[Place]:
    """Each known name once: where an amount goes after it, or else the first time."""
    starts = sorted(each.start for each in places)

    def measured(place: Place) -> bool:
        later = [start for start in starts if start > place.start]
        until = later[0] if later else len(text)
        return any(
            place.start < amount.start < until
            and not APART.search(text[place.end : amount.start])
            for amount in amounts
        )

    chosen: dict[int, Place] = {}
    for place in places:
        kept = chosen.get(place.name)
        if kept is None or (measured(place) and not measured(kept)):
            chosen[place.name] = place
    return [p for p in places if p.name < 0 or chosen[p.name] == p]


def _groups(
    places: Sequence[Place], amounts: Sequence[Strength]
) -> list[tuple[list[Place], list[int]]]:
    """Each run of substances with the amounts that go right after it."""
    groups: list[tuple[list[Place], list[int]]] = [([], [])]
    marks: list[tuple[int, int, Place | None]] = [
        *((place.start, -1, place) for place in places),
        *((amount.start, number, None) for number, amount in enumerate(amounts)),
    ]
    marks.sort(key=lambda mark: mark[0])
    for _, number, place in marks:
        if place is None:
            groups[-1][1].append(number)
        elif groups[-1][1]:
            groups.append(([place], []))
        else:
            groups[-1][0].append(place)
    return groups

"""Rules that read the amounts written in the description of a medicine.

`find` gives every amount of a text with its unit, what it comes in and where it is
written: "30 MG/5 ML" is 30 mg per 5 mL. It leaves out what is not a strength: the
volume, what the pack holds and the numbers that are part of a name.

A unit is a UCUM code of the list of units. An amount without a unit has none, and
nobody guesses which it is.
"""

import re
from dataclasses import dataclass, replace

from colombia_medicines_normalizer.ingredient_rules import plain

NUMBER = r"\d+(?:[.,]\d+)*"
# The units of an amount, as they are written in plain capitals.
UNITS = {
    "MG": "mg", "MGS": "mg", "MGR": "mg", "MGRS": "mg", "MILIGRAMO": "mg",
    "MILIGRAMOS": "mg",
    "G": "g", "GR": "g", "GRS": "g", "GM": "g", "GMS": "g", "GRAMO": "g", "GRAMOS": "g",
    "MCG": "ug", "MCGS": "ug", "UG": "ug", "MICROGRAMO": "ug", "MICROGRAMOS": "ug",
    "NG": "ng", "KG": "kg",
    "UI": "[iU]", "IU": "[iU]", "UNIDADES INTERNACIONALES": "[iU]",
    "MUI": "10*6.[iU]", "MIU": "10*6.[iU]",
    "MILLONES UI": "10*6.[iU]", "MILLON UI": "10*6.[iU]",
    "MILLONES DE UI": "10*6.[iU]", "MILLON DE UI": "10*6.[iU]",
    "MILLONES DE UNIDADES INTERNACIONALES": "10*6.[iU]",
    "MILLONES": "10*6", "MILLON": "10*6",
    "MILLONES DE UNIDADES": "10*6.[arb'U]",
    "U": "[arb'U]", "UNIDAD": "[arb'U]", "UNIDADES": "[arb'U]", "UNID": "[arb'U]",
    "UFC": "[CFU]", "CFU": "[CFU]",
    "MILLONES UFC": "10*6.[CFU]", "MILLONES DE UFC": "10*6.[CFU]",
    "MEQ": "meq", "MMOL": "mmol", "UMOL": "umol",
    "MCI": "mCi", "MBQ": "MBq", "GBQ": "GBq", "KBQ": "kBq", "UCI": "uCi",
    "LF": "[Lf]", "PPM": "[ppm]", "%": "%",
    "% P/P": "g/100.g", "% W/W": "g/100.g", "% P/V": "g/100.mL", "% W/V": "g/100.mL",
    "% V/V": "mL/100.mL",
}  # fmt: skip
VOLUMES = {
    "ML": "mL", "CC": "mL", "MILILITRO": "mL", "MILILITROS": "mL", "L": "L", "LT": "L",
    "LITRO": "L", "LITROS": "L",
}  # fmt: skip
# What an amount comes in, after a slash.
PER = {
    **VOLUMES,
    "G": "g", "GR": "g", "GRAMO": "g", "GRAMOS": "g",
    "DOSIS": "{dose}",
}  # fmt: skip
TIMES = {"H": "h", "HR": "h", "HORA": "h", "HORAS": "h"}


def _either(words: dict[str, str]) -> str:
    longest = sorted(words, key=lambda word: (-len(word), word))
    return "|".join(re.escape(word).replace(r"\ ", " ?") for word in longest)


END = r"(?![A-Z0-9])"
UNIT = rf"(?:{_either(UNITS)}){END}|%"
AMOUNT = re.compile(rf"(?<![A-Z\d.,])({NUMBER}) ?({UNIT})?")
VOLUME = re.compile(rf" ?(?:ML|(?:{_either(VOLUMES)}){END})")
AFTER_SLASH = re.compile(
    rf" ?(?:/|(?:POR|EN|CADA)(?: CADA)? (?=\d)) ?({NUMBER})? ?({_either(PER)}){END}"
)
# Each unit of the product, as a tablet: "10 MG/1U". It is not one of activity, which
# goes alone or with what it comes in: "100 U/ML".
EACH_UNIT = re.compile(rf" ?/ ?1 ?(?:UNIDAD|UNID|U){END}")
PER_TIME = re.compile(rf" ?/ ?({_either(TIMES)}){END}")
# Between two amounts that share the unit or what they come in: "160/12.5 MG".
TOGETHER = re.compile(r" ?(?:[/+\-]|Y|X(?= ?\d)) ?")
# What goes before a number that says how much the pack holds.
PACK = re.compile(
    r"(?:\b(?:X|POR|CON|DE|CAJA|FRASCO|FRASCOS|TUBO|BLISTER|BOLSA|BOLSAS|VIAL|VIALES|"
    r"AMPOLLA|AMPOLLAS|POTE|SOBRE|SOBRES|JERINGA) ?)$"
)
ONLY_X = re.compile(r"\b(?:X|POR|CON|CAJA|FRASCO|FRASCOS|BLISTER|TUBO) ?$")
COUNTED = re.compile(
    rf" ?(?:DOSIS|HORAS|HRS?|H|DIAS|ANOS|MESES|MM|CM2?|M2|M3|KCAL|CAL|MOSM\S*|SOBRES|"
    rf"VIALES|AMPOLLAS|FRASCOS|PARCHES|UNIDADES|TOMAS|SEMANAS|CEPAS|VALENTE|EN 1){END}"
)
PIECES = re.compile(
    rf" ?(?:TABLETAS?|COMPRIMIDOS?|CAPSULAS?|GRAGEAS?|TABS?|CAPS?|OVULOS?){END}"
)
# A number that is part of a name: "VITAMINA B 12", "OMEGA 3", "NO. 2", "IODO 131".
NAMED = re.compile(
    r"\b(?:NO\.?|N\.?|NRO\.?|NUM\.?|NUMERO|OMEGA|TIPO|VITAMINA(?: [A-Z])?|"
    r"FACTOR|ALFA|BETA|GAMMA|"
    r"INTERLEUCINA|PEG|MACROGOL|POLISORBATO|IODO|YODO|TECNECIO|TC|MO|SM|LU|GA|TL|F|SR|XE|I|"
    r"SERIE|COD|COD:|COVID|LOTE|REF|FPS|SPF|CI|EXPEDIENTE|FORMULA|VPH|CA|ACIDO) ?-?$"
)
# A long number after the letter of a vitamin is how much: "VITAMINA C 1000".
VITAMIN = re.compile(r"\bVITAMINA [A-Z] ?$")
SMALL = frozenset({"mg", "g", "ug", "ng", "kg"})
# The units that share what they come in with the next amount.
MASSES = SMALL | {"[iU]", "[arb'U]", "meq", "mmol"}


@dataclass(frozen=True)
class Strength:
    """An amount of a text, with the place it was read from in `start` and `end`."""

    amount: str
    unit: str
    per_amount: str
    per_unit: str
    start: int
    end: int
    text: str


def spaced(text: str) -> str:
    """The text in plain capitals, with the numbers and the units apart from the words.

    "LORATADINA10MGTABLETAS" is "LORATADINA 10 MG TABLETAS" and "U.I." is "UI".
    """
    text = plain(re.sub(r"[æÆ](?=[gG]\b)", "u", text).replace("μ", "u"))
    text = re.sub(r"\bM\. ?U\. ?I\b\.?|\bM\. ?I\. ?U\b\.?", "MUI", text)
    text = re.sub(r"(?<![A-Z])U\. ?I\b\.?|(?<![A-Z])I\. ?U\b\.?", "UI", text)
    text = re.sub(r"(?<=\d)\.? ?U ?\. ?I\b\.?", " UI", text)
    text = re.sub(r"(?<=\d) ?U L\b(?= ?/| |$)", " UI", text)
    text = re.sub(r"% ?\(? ?([PWV]) ?/ ?([PWV])\b ?\)?", r"% \1/\2 ", text)
    text = re.sub(r"(?<=\d)'(?=\d{3})", ".", text)
    # "100 000 UI": the spaces go between the thousands.
    text = re.sub(
        r"(?<![\d.,/])(\d{1,3})((?: 000)+)(?= ?UI)",
        lambda match: match[0].replace(" ", ""),
        text,
    )
    # "4. 25", "50. 000": one number with a space inside.
    text = re.sub(
        r"(?<![\d.,])(\d+[.,]) (?=\d+ ?(?:MG|MCG|G|UI|UG|%)(?![A-Z]))", r"\1", text
    )
    text = re.sub(
        r"(?<![\d.,])(\d+) ([.,]\d+)(?= ?(?:MG|MCG|G|UI|UG|%))", r"\1\2", text
    )
    # "TABLETAS X10 MG", "SL1 MG".
    text = re.sub(
        r"\b([A-Z]{1,3})(?=\d[\d.,]* ?(?:MG|MCG|UI|G|%)(?![A-Z]))", r"\1 ", text
    )
    # "0.5 .MG", "132.MG", "100MG." and "10 MGTABLETAS".
    text = re.sub(r"(?<=\d)[.,] ?(?=(?:MG|MCG|G|UI|UG|ML|%)(?![A-Z]))", " ", text)
    text = re.sub(
        r"(?<=\d)( ?)(MG|MCG|UG|ML|UI|G)(?=(?:TAB|CAP|COMP|GRAG|POLVO|SOL|SUSP|CREMA|"
        r"JARABE|INY|LIOF|GEL\b|VIAL|AMP|FRASC|OVUL|GRAN|EQUIV|COMO|CON\b|POR\b|"
        r"DE\b|DE [A-Z]|"
        r"UNG|LOC|SUPO|PARCH|RETARD|INHAL|GOTAS|EMUL|SPRAY|AEROS|X\b|X\d))",
        r" \2 ",
        text,
    )
    text = re.sub(
        r"(?<=\d)(?=(?:MG|MCG|UG|ML|UI|MEQ|G|GR|MUI|MCI|MBQ)(?![A-Z]))", " ", text
    )
    text = re.sub(r"(\d) ?(MG|MCG|UG|G|UI|ML)(?=\d)", r"\1 \2 ", text)
    text = re.sub(
        r"(?<=[A-Z]{3})(?=\d+(?:[.,]\d+)* ?(?:MG|MCG|UG|UI|G|ML|%|$|[/+ ]))", " ", text
    )
    text = re.sub(
        r"(?<=\d)(?=(?:TABL|CAPS|COMPR|GRAG|SOLUC|SUSPEN|POLVO|INYEC))", " ", text
    )
    text = re.sub(r"\b(MG|MCG|UG|UI|ML|G)\.(?=[ ,;/)+\-]|$)", r"\1", text)
    text = re.sub(r"\bUI(?=[A-Z]{5})", "UI ", text)
    return " ".join(text.split())


def number(text: str, unit: str, *, raw: bool = False) -> str:
    """The number with a point for the decimals: "400.000" UI is 400000.

    Three digits after a point are thousands with UI and decimals with mg, as in
    0.125 mg. In a name, "1.000 MG" is a thousand; in a raw material (`raw`), one.
    """
    signs = re.findall(r"[.,]", text)
    whole, *rest = re.split(r"[.,]", text)
    if not rest:
        return whole.lstrip("0") or "0"
    if len(set(signs)) == 1 and len(signs) > 1:
        thousands = all(len(part) == 3 for part in rest)
    elif len(rest) == 1 and len(rest[0]) == 3 and whole.strip("0"):
        mass = unit in SMALL or unit in ("%", "meq", "mmol")
        round_number = rest[0] == "000" and not raw and len(whole) < 3
        thousands = not mass or (round_number and unit != "g")
    else:
        thousands = False
    if thousands:
        return (whole + "".join(rest)).lstrip("0") or "0"
    decimals = rest[-1].rstrip("0")
    whole = "".join((whole, *rest[:-1])).lstrip("0") or "0"
    return f"{whole}.{decimals}" if decimals else whole


def find(text: str, *, raw: bool = False) -> list[Strength]:
    """The amounts of a text that `spaced` gave, in their order.

    In a raw material (`raw`), a percentage says how concentrated it comes, and an
    amount per gram too: none of them is an amount of the medicine.
    """
    found: list[Strength] = []
    bare: list[Strength] = []
    at = 0
    while match := AMOUNT.search(text, at):
        at = match.end()
        written, unit = match[1], _unit(match[2])
        before, after = text[: match.start()], text[match.end() :]
        # A ratio, "1:200.000", or a code, "COD:1001".
        if before.endswith(":") or re.match(r" ?: ?\d", after):
            continue
        if not unit:
            if volume := VOLUME.match(text, at):
                each = EACH_UNIT.match(text, volume.end())
                at = each.end() if each else at
                continue
            if raw and (one := _first_of_two(text, match)):
                found.append(one)
                at = one.end
            elif not raw and (strength := _bare(text, match)):
                bare.append(strength)
            continue
        end = match.end()
        per_amount = per_unit = ""
        if per := AFTER_SLASH.match(text, end):
            mass = per[2] in ("G", "GR", "GRAMO", "GRAMOS")
            slash = "/" in per[0]
            if raw and mass:
                at = per.end()
                continue
            # "80 MG/2 G" is two amounts; "2 MG/G" is one, and so is "1 MG/100 G".
            two = mass and per[1] and unit in SMALL and float(number(per[1], "g")) < 10
            if not (two or (mass and not slash)):
                per_unit = PER[per[2]]
                per_amount = number(per[1], per_unit) if per[1] else "1"
                end = per.end()
        elif (time := PER_TIME.match(text, end)) and unit in ("mg", "ug"):
            unit, end = f"{unit}/{TIMES[time[1]]}", time.end()
        elif each := EACH_UNIT.match(text, end):
            end = each.end()
        if raw and re.search(r"\bCADA ?$", before):
            continue  # "CADA 100 G DE CREMA": how much medicine, not of the substance.
        if raw and unit.startswith(("%", "g/100", "mL/100")):
            continue
        if not raw and _held(before, unit, found):
            continue
        at = end
        found.append(
            Strength(
                number(written, unit, raw=raw), unit, per_amount, per_unit,
                match.start(), end, text[match.start() : end].strip(),
            )
        )  # fmt: skip
    if raw:
        return found
    return _same_twice(text, _shared(text, found, bare))


def _first_of_two(text: str, match: re.Match[str]) -> Strength | None:
    """The first amount of a range: "1038.78 - 1338.75 G"."""
    rest = re.compile(rf" ?- ?{NUMBER} ?({UNIT})").match(text, match.end(1))
    if not rest or _unit(rest[1]).startswith("%"):
        return None
    unit = _unit(rest[1])
    start, end = match.start(1), rest.end()
    amount = number(match[1], unit, raw=True)
    return Strength(amount, unit, "", "", start, end, text[start:end])


def last_number(text: str) -> Strength | None:
    """The number that ends a text, without a unit: "EQUIVALENTE A LORAZEPAM 2"."""
    match = re.search(r"(?<=[A-Z]{4} )(?<!TABLETA )(\d+(?:[.,]\d+)?)[ .)]*$", text)
    if not match or not match[1].strip("0.,"):
        return None
    amount = number(match[1], "", raw=True)
    return Strength(amount, "", "", "", match.start(1), match.end(1), match[1])


def _unit(written: str | None) -> str:
    if not written:
        return ""
    if written in UNITS:
        return UNITS[written]
    squashed = written.replace(" ", "")
    return next(UNITS[each] for each in UNITS if each.replace(" ", "") == squashed)


def _held(before: str, unit: str, found: list[Strength]) -> bool:
    """Whether the amount says how much the pack holds: "CREMA 1 % TUBO X 20 G"."""
    return unit == "g" and bool(found) and bool(PACK.search(before))


def _bare(text: str, match: re.Match[str]) -> Strength | None:
    """The amount without a unit of "MARCA 400 TABLETAS", if it can be nothing else."""
    before, after = text[: match.start()], text[match.end(1) :]
    named = NAMED.search(before) and not (
        re.match(r" ?/ ?\d", after)
        or (VITAMIN.search(before) and re.match(r"\d{3}", match[1]))
    )
    if (
        ONLY_X.search(before)
        or named
        or (match[1] == "131" and re.match(r" ?I\b", after))
        or COUNTED.match(after)
        or re.match(r"[A-Z]|-[A-Z]| ?EN 1\b| ?%", after)
        or (re.search(r"[A-Z]-$", before) and not re.search(r"[A-Z]{4}-$", before))
        or not re.search(r"[A-Z]{2}", before)
        or not match[1].strip("0.,")
        or len(re.sub(r"\D", "", match[1])) > 7
    ):
        return None
    plain_number = match[1].isdigit()
    amount = match[1] if plain_number else number(match[1], "", raw=False)
    return Strength(amount, "", "", "", match.start(1), match.end(1), match[1])


def _shared(text: str, found: list[Strength], bare: list[Strength]) -> list[Strength]:
    """The amounts with the unit and the volume that they share with the next one.

    In "160/12.5 MG" both are mg, and in "80 MG + 400 MG/5 ML" both come in 5 mL. A
    number without a unit that shares nothing counts only when no other amount does.
    """
    every = sorted([*found, *bare], key=lambda each: each.start)
    done: list[Strength] = []
    for index in range(len(every) - 1, -1, -1):
        one = every[index]
        after = done[0] if done else None
        if after:
            joined = TOGETHER.fullmatch(text[one.end : after.start])
            if not one.unit and joined and after.unit:
                one = _again(replace(one, unit=after.unit))
            # "12 MG (8 MG/ML)" are not two amounts that come in the same.
            opens = re.fullmatch(r" ?\(", text[one.end : after.start])
            if after.per_unit and not (one.per_unit or opens) and one.unit in MASSES:
                one = replace(one, per_amount=after.per_amount, per_unit=after.per_unit)
        done.insert(0, one)
    with_unit = [each for each in done if each.unit]
    if not with_unit:
        return done
    kept = []
    for index, one in enumerate(done):
        chained = index and TOGETHER.fullmatch(text[done[index - 1].end : one.start])
        if one.unit or (chained and not PIECES.match(text, one.end)):
            kept.append(one)
    return kept


def _again(strength: Strength) -> Strength:
    return replace(strength, amount=number(strength.text, strength.unit))


def _same_twice(text: str, found: list[Strength]) -> list[Strength]:
    """Without the amounts that say again what another one says.

    "1 % (10 MG/ML)" is one amount, the one in mg. So is "500 MG/5 ML (100 MG/ML)", the
    first one.
    """
    left: list[Strength] = []
    for one in found:
        if left and "(" in text[left[-1].end : one.start]:
            again = replace(one, start=0, end=0, text="")
            if any(replace(each, start=0, end=0, text="") == again for each in left):
                continue
        rate = _rate(one)
        same = [
            index
            for index, other in enumerate(left)
            if rate is not None
            and (known := _rate(other)) is not None
            and abs(known - rate) <= 0.02 * rate
            and (one.unit == "%") + (other.unit == "%") < 2
            and not re.search(
                r"[+Y]", re.sub(r"[A-Z]{2,}", "", text[other.end : one.start])
            )
            and (one.unit == "%" or other.unit == "%" or one.per_unit)
        ]
        if not same:
            left.append(one)
        elif left[same[0]].unit == "%":
            left[same[0]] = one
    masses = [each for each in left if each.unit != "%"]
    if len(masses) == 1 and len(left) == 2 and "(" in text[left[0].start : left[1].end]:
        return masses
    # "5 MG (5 MG/ML)": one amount, with what it comes in.
    # "5.3 MG (16 UI)": the first of the two units.
    # "12 MG (8 MG/ML)": how much there is, and not how concentrated.
    if len(left) == 2 and (
        left[0].unit != left[1].unit or (left[1].per_unit and not left[0].per_unit)
    ):
        between = text[left[0].end : left[1].start]
        closes = text[left[1].end :].lstrip().startswith(")")
        if re.fullmatch(r" ?\(=? ?", between) and closes:
            first, second = left
            equal = (first.amount, first.unit) == (second.amount, second.unit)
            return [second if equal else first]
    return left


def _rate(one: Strength) -> float | None:
    """The milligrams in each mL or g, to know when two amounts are the same."""
    amount = float(one.amount)
    if one.unit in ("%", "g/100.g", "g/100.mL"):
        return amount * 10
    factor = {"mg": 1.0, "g": 1000.0, "ug": 0.001}.get(one.unit)
    if factor is None or one.per_unit not in ("mL", "g"):
        return None
    per = float(one.per_amount)
    return amount * factor / per if per else None

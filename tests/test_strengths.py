"""Tests of the rules that read the amounts. The texts are of neither labelled set."""

import pytest

from colombia_medicines_normalizer import units
from colombia_medicines_normalizer.strengths import (
    PER,
    UNITS,
    find,
    last_number,
    spaced,
)


def amounts(text: str, *, raw: bool = False) -> list[str]:
    """Each amount as "250 mg/5 mL"."""
    return [
        f"{one.amount} {one.unit}".strip()
        + (f"/{one.per_amount} {one.per_unit}" if one.per_unit else "")
        for one in find(spaced(text), raw=raw)
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("LORATADINA 10 MG TABLETAS", ["10 mg"]),
        ("LORATADINA10MGTABLETAS", ["10 mg"]),
        ("MARCA® 0,5 MG", ["0.5 mg"]),
        ("PENICILINA 1.000.000 U.I.", ["1000000 [iU]"]),
        ("NISTATINA 100 000 U.I. SUSPENSION", ["100000 [iU]"]),
        ("AMOXICILINA 250 MG/5 ML", ["250 mg/5 mL"]),
        ("SEDANTE (1MG/ML)", ["1 mg/1 mL"]),
        ("CREMA AL 2 %", ["2 %"]),
        ("ALENDRONATO TABLETAS X10 MG", ["10 mg"]),
        # Two amounts that share the unit or what they come in.
        ("AMLODIPINO VALSARTAN 5/160 MG", ["5 mg", "160 mg"]),
        ("TRIMETOPRIM 80 MG + SULFA 400 MG/5 ML", ["80 mg/5 mL", "400 mg/5 mL"]),
        ("OLMETAN PLUS 40/5/12.5 TABLETAS", ["40", "5", "12.5"]),
        # The same amount said twice is one.
        ("CARBAMAZEPINA 200 MG (OTRA 200 MG)", ["200 mg"]),
        ("CARBOPLATINO 10 MG/ML (150 MG/15ML)", ["10 mg/1 mL"]),
        ("SOMATROPINA 12MG (8MG/ML)", ["12 mg"]),
        ("PROPOFOL 1% (10 MG/ML)", ["10 mg/1 mL"]),
        ("SOMATROPINA 5.3 MG (16 U.I.)", ["5.3 mg"]),
        # Alone and again per mL: one amount, with what it comes in.
        ("MARCA 5 MG (5 MG/ML)", ["5 mg/1 mL"]),
        ("TRIMETOPRIM SULFA SUSPENSION F 80/400 MG", ["80 mg", "400 mg"]),
        # A number without a unit, when it can be nothing else.
        ("VITAMINA C 1000", ["1000"]),
        ("SERTRALINA MARCA 50", ["50"]),
        # "1U" after a slash is each unit of the product, and not another amount.
        ("LORATADINA 10mg/1U TABLETA", ["10 mg"]),
        ("LORATADINA 10 MG/1 U TABLETA", ["10 mg"]),
        ("LORATADINA 10 mg / 1 unidad CAPSULA", ["10 mg"]),
        ("AMPICILINA 1g/1U POLVO", ["1 g"]),
        ("LEVOTIROXINA 25µg/1U TABLETA", ["25 ug"]),
        ("NISTATINA 500.000UI/1U GRAGEA", ["500000 [iU]"]),
        ("CODEINA 8mg/1U + ACETAMINOFEN 1g/1U TABLETA", ["8 mg", "1 g"]),
        ("AGUA ESTERIL 50mL/1U SOLUCION", []),
        # The first "U" is of activity, and the second one is not.
        ("HIALURONIDASA 1500U/1U POLVO", ["1500 [arb'U]"]),
        # Units of activity stay as they were.
        ("INSULINA GLARGINA 100 U/ML", ["100 [arb'U]/1 mL"]),
        ("INSULINA 100 UNIDADES/ML", ["100 [arb'U]/1 mL"]),
        ("HEPARINA 25000 U/5 ML", ["25000 [arb'U]/5 mL"]),
        ("GLUCAGON 1 MG/1 UI", ["1 mg", "1 [iU]"]),
        ("ALGO 5 MG/10 U", ["5 mg", "10 [arb'U]"]),
        ("ALGO 5 MG + 1 U", ["5 mg", "1 [arb'U]"]),
        ("TOXINA 1 U", ["1 [arb'U]"]),
        # What is not a strength.
        ("BICARBONATO DE SODIO X 10 ML AMPOLLA", []),
        ("CREMA 1 % TUBO X 20 G", ["1 %"]),
        ("MARCA X 30 TABLETAS", []),
        ("VITAMINA B12", []),
        ("VACUNA COVID-19", []),
        ("YODURO DE SODIO 131 I", []),
        ("OMEGA 3 CAPSULAS", []),
        ("DILUCION 1:200.000", []),
    ],
)
def test_the_amounts_of_a_name(text: str, expected: list[str]) -> None:
    assert amounts(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("BESILATO DE AMLODIPINO 3.472 MG", ["3.472 mg"]),
        ("OMEPRAZOL PELLETS 8.5 % 20 MG", ["20 mg"]),
        ("VITAMINA A 440 UI/G", []),
        ("CADA 100 G DE CREMA CONTIENE BETAMETASONA 51.45 MG", ["51.45 mg"]),
        ("CODEINA 1038.78 - 1338.75 G", ["1038.78 g"]),
        ("ALGO 5 - 10 %", []),
        ("BETAMETASONA VALERATO 0.05GCOMO BETAMETASONA", ["0.05 g"]),
    ],
)
def test_the_amounts_of_a_raw_material(text: str, expected: list[str]) -> None:
    assert amounts(text, raw=True) == expected


def test_the_number_that_ends_a_text_is_the_amount_after() -> None:
    for text in ("LORAZEPAM 2", "LORAZEPAM 2.0 )."):
        found = last_number(text)
        assert found and found.amount == "2"
    assert last_number("TABLETA 2") is None


def test_an_amount_says_where_it_is() -> None:
    text = spaced("AMOXICILINA 250 MG/5 ML POLVO")
    (one,) = find(text)
    assert text[one.start : one.end] == one.text == "250 MG/5 ML"
    text = spaced("LORATADINA 10mg/1U TABLETA")
    (one,) = find(text)
    assert text[one.start : one.end] == one.text == "10 MG/1U"


def test_every_unit_is_well_formed_ucum() -> None:
    from ucumvert import get_ucum_parser

    parser = get_ucum_parser()
    for code in {*UNITS.values(), *PER.values()}:
        parser.parse(code)
    # The most used ones are codes of the list of units.
    known = {row.ucum for row in units.read()[0]}
    assert {"mg", "g", "ug", "%", "[iU]", "meq", "mg/mL"} <= known

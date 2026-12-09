"""The units of the CUM, written as UCUM codes.

Most tests build a small list that follows every rule, break one rule and
look for the problem `units.check` reports. The last tests check the list the
package carries, and that every code in it is a UCUM code.
"""

import csv
import dataclasses
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from ucumvert import InvalidUcumError, parse_ucum

from colombia_medicines_normalizer import sources, units
from colombia_medicines_normalizer.sources import CumUnit, FdaUnit
from colombia_medicines_normalizer.units import Unit, UnitsError, Variant

FDA = [
    FdaUnit("C28253", "mg", "MILLIGRAM"),
    FdaUnit("C48579", "[iU]", "INTERNATIONAL UNITS"),
    FdaUnit("C75765", "[arb'U]", "ARBITRARY UNITS"),
]
CUM = [
    CumUnit("mg", 10, 5),
    CumUnit("MG", 2, 1),
    CumUnit("UI", 3, 2),
    CumUnit("æg", 2, 1),
    CumUnit("U", 1, 1),
    CumUnit("c.s.p.", 1, 1),
    CumUnit("KIU", 1, 1),
]
UNITS = [
    Unit("mg", "miligramo", "fda", "C28253", "", "no"),
    Unit("[iU]", "unidad internacional", "fda", "C48579", "", "no"),
    Unit("ug", "microgramo", "ucum", "", "", "no"),
    Unit("[arb'U]", "unidad arbitraria", "fda", "C75765", "", "no"),
]
VARIANTS = [
    Variant("mg", "mg", "", "", "no"),
    Variant("MG", "mg", "", "", "no"),
    Variant("UI", "[iU]", "", "", "no"),
    Variant("æg", "ug", "encoding", "æ en lugar de µ", "no"),
    Variant("U", "[arb'U]", "generic", "", "no"),
    Variant("c.s.p.", "", "not_a_unit", "", "no"),
    Variant("KIU", "", "unclear", "Kilo UI o unidades de calicreína", "no"),
]


def write(path: Path, kind: type, items: list[Any]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow([field.name for field in dataclasses.fields(kind)])
        writer.writerows(dataclasses.astuple(item) for item in items)


Check = Callable[..., list[str]]


@pytest.fixture
def check(tmp_path: Path) -> Check:
    """Write a small list and its sources, with changes, and check them."""

    def run(
        *,
        units_list: list[Unit] = UNITS,
        variants: list[Variant] = VARIANTS,
        cum: list[CumUnit] = CUM,
        fda: list[FdaUnit] = FDA,
    ) -> list[str]:
        source_dir = tmp_path / "sources"
        units_dir = tmp_path / "units"
        source_dir.mkdir(exist_ok=True)
        units_dir.mkdir(exist_ok=True)
        write(source_dir / "cum_units.csv", CumUnit, cum)
        write(source_dir / "fda_units.csv", FdaUnit, fda)
        write(units_dir / units.UNITS, Unit, units_list)
        write(units_dir / units.VARIANTS, Variant, variants)
        return units.check(units_dir, source_dir)

    return run


def changed(items: list[Any], index: int, **changes: str) -> list[Any]:
    return [
        dataclasses.replace(item, **changes) if number == index else item
        for number, item in enumerate(items)
    ]


# A list that follows every rule ------------------------------------------------


def test_a_list_that_follows_every_rule_has_no_problems(check: Check) -> None:
    assert check() == []


def test_read_returns_the_units_and_variants_as_written(tmp_path: Path) -> None:
    write(tmp_path / units.UNITS, Unit, UNITS)
    write(tmp_path / units.VARIANTS, Variant, VARIANTS)

    assert units.read(tmp_path) == (UNITS, VARIANTS)


def test_read_refuses_a_file_with_other_columns(tmp_path: Path) -> None:
    (tmp_path / units.UNITS).write_text("code,name\nmg,miligramo\n")
    write(tmp_path / units.VARIANTS, Variant, VARIANTS)

    with pytest.raises(UnitsError) as error:
        units.read(tmp_path)

    assert error.value.problems == (
        "units.csv: the columns should be ucum, name, source, fda_code, note, reviewed",
    )


# The units ---------------------------------------------------------------------


def test_codes_and_names_are_not_repeated(check: Check) -> None:
    problems = check(units_list=[*UNITS, UNITS[2]])

    assert "'ug': the code is repeated" in problems
    assert "'ug': the name 'microgramo' is repeated" in problems


@pytest.mark.parametrize(
    ("field", "value", "problem"),
    [
        ("source", "who", "'ug': unknown source 'who'"),
        ("reviewed", "si", "'ug': reviewed should be yes or no, not 'si'"),
    ],
)
def test_coded_fields_take_known_values(
    check: Check, field: str, value: str, problem: str
) -> None:
    assert problem in check(units_list=changed(UNITS, 2, **{field: value}))


def test_a_code_the_fda_lists_says_so_with_its_nci_code(check: Check) -> None:
    problems = check(units_list=changed(UNITS, 0, source="ucum", fda_code=""))

    assert problems == [
        "'mg': source should be 'fda': the FDA lists it",
        "'mg': fda_code should be 'C28253'",
    ]


def test_a_code_the_fda_does_not_list_says_so(check: Check) -> None:
    problems = check(units_list=changed(UNITS, 2, source="fda", fda_code="C48152"))

    assert problems == [
        "'ug': source should be 'ucum': the FDA does not list it",
        "'ug': fda_code should be ''",
    ]


def test_a_unit_no_text_leads_to_is_refused(check: Check) -> None:
    extra = Unit("mL", "mililitro", "ucum", "", "", "no")

    assert check(units_list=[*UNITS, extra]) == ["'mL': no text leads to it"]


# The variants ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("field", "value", "problem"),
    [
        ("flag", "rare", "'MG': unknown flag 'rare'"),
        ("reviewed", "", "'MG': reviewed should be yes or no, not ''"),
        ("ucum", "mgg", "'MG': unknown unit 'mgg'"),
    ],
)
def test_variant_fields_take_known_values(
    check: Check, field: str, value: str, problem: str
) -> None:
    assert problem in check(variants=changed(VARIANTS, 1, **{field: value}))


def test_only_a_text_that_is_no_unit_or_unclear_has_no_code(check: Check) -> None:
    no_code = check(variants=changed(VARIANTS, 1, ucum=""))
    coded = check(variants=changed(VARIANTS, 5, ucum="mg"))

    assert "'MG': no unit; only a text flagged not_a_unit or unclear has none" in (
        no_code
    )
    assert "'c.s.p.': flagged not_a_unit, so it leads to no unit" in coded


def test_an_unclear_text_says_why(check: Check) -> None:
    problems = check(variants=changed(VARIANTS, 6, note=""))

    assert problems == ["'KIU': flagged unclear without a note saying why"]


def test_every_unit_of_the_cum_has_exactly_one_variant(check: Check) -> None:
    problems = check(
        variants=[*VARIANTS[:1], *VARIANTS[2:], VARIANTS[2]],
        cum=[*CUM, CumUnit("mL", 1, 1)],
    )

    assert "'MG': no variant for this unit of the CUM" in problems
    assert "'mL': no variant for this unit of the CUM" in problems
    assert "'UI': the unit has 2 variants" in problems


def test_a_variant_of_a_unit_the_cum_no_longer_has_is_refused(
    check: Check,
) -> None:
    assert check(cum=CUM[:-1]) == ["'KIU': the CUM no longer has this unit"]


def test_texts_that_read_the_same_lead_to_the_same_unit(check: Check) -> None:
    problems = check(variants=changed(VARIANTS, 1, ucum="[iU]"))

    assert problems == [
        "'MG': texts that read the same lead to different units: [iU], mg"
    ]


# The list the package carries ----------------------------------------------------


def test_the_package_list_follows_every_rule() -> None:
    assert units.check() == []


def test_every_code_of_the_package_list_is_ucum() -> None:
    package_units, _variants = units.read(units.DEFAULT_DIR)
    invalid = []
    for unit in package_units:
        try:
            parse_ucum(unit.ucum)
        except InvalidUcumError:
            invalid.append(unit.ucum)

    assert invalid == []


def test_ucum_check_refuses_a_code_ucum_does_not_have() -> None:
    with pytest.raises(InvalidUcumError):
        parse_ucum("UI")


def test_the_package_list_covers_every_unit_of_the_cum() -> None:
    _units, variants = units.read(units.DEFAULT_DIR)
    cum: list[CumUnit] = sources.read_list(sources.DEFAULT_DEST, "cum_units.csv")

    assert sorted(v.text for v in variants) == sorted(row.unit for row in cum)

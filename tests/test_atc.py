"""The ATC codes that the CUM declares for each ingredient.

Most tests make a small list and look at one warning or break one rule. The last
tests check the list the package carries, above all that no code of another
substance goes without a warning.
"""

import dataclasses
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from colombia_medicines_normalizer import atc, ingredients, sources
from colombia_medicines_normalizer.atc import (
    AtcError,
    Check,
    IngredientAtc,
    Retired,
)
from colombia_medicines_normalizer.cli import main
from colombia_medicines_normalizer.ingredients import Ingredient, Variant
from colombia_medicines_normalizer.sources import CumAtc

NAMES = {
    "IBUPROFENO": "ibuprofeno",
    "NAPROXENO": "naproxeno",
    "ZOPICLONA": "zopiclona",
    "ESZOPICLONA (ISOMERO DE ZOPICLONA)": "eszopiclona",
    "HIOSCINA": "hioscina",
    "ADVIL": "advil",
}
SAME_AS = {"advil": "ibuprofeno"}


def variant(text: str, ingredient: str, flag: str = "") -> Variant:
    row = dict.fromkeys((field.name for field in dataclasses.fields(Variant)), "")
    row |= {"text": text, "ingredient": ingredient, "flag": flag, "reviewed": "no"}
    row |= {"split": "train", "method": "rules"}
    return Variant(**row)


VARIANTS = [
    *(variant(text, name) for text, name in NAMES.items()),
    variant("ALMIDON", "almidon", "not_active"),
    variant("X-1", "", "unclear"),
]
CUM = [
    CumAtc("IBUPROFENO", "M01AE01", "IBUPROFENO", 40, 8),
    CumAtc("ADVIL", "M01AE01", "", 2, 0),
    CumAtc("ALMIDON; IBUPROFENO", "M01AE01", "IBUPROFENO", 1, 0),
    CumAtc("IBUPROFENO", "M01AE02", "", 3, 0),
    CumAtc("NAPROXENO", "M01AE02", "NAPROXENO", 9, 0),
    CumAtc("IBUPROFENO", "M01AE", "", 1, 0),
    CumAtc("IBUPROFENO", "", "", 5, 0),
    CumAtc("IBUPROFENO", "N02AJ08", "", 1, 0),
    CumAtc("HIOSCINA; IBUPROFENO", "N02AJ08", "", 6, 0),
    CumAtc("HIOSCINA", "A03BB01", "", 4, 4),
    CumAtc("ZOPICLONA", "N05CF01", "ZOPICLONA", 9, 0),
    CumAtc(
        "ESZOPICLONA (ISOMERO DE ZOPICLONA)",
        "N05CF01",
        "ESZOPICLONA (ISOMERO DE ZOPICLONA)",
        2,
        0,
    ),
    CumAtc("X-1", "V08AA05", "", 1, 0),
]


def make(**changes: Any) -> dict[tuple[str, str], IngredientAtc]:
    rows = atc.generate(CUM, VARIANTS, SAME_AS, **changes)
    return {(row.id, row.atc): row for row in rows}


# The warnings -------------------------------------------------------------------


def test_the_name_of_the_code_confirms_it() -> None:
    row = make()["ibuprofeno", "M01AE01"]

    # A synonym counts with its ingredient, and an excipient does not count.
    assert row.registrations == 43
    assert (row.warning, row.basis, row.split) == ("", "cum_name", "train")


@pytest.mark.parametrize(
    ("pair", "warning", "other"),
    [
        (("ibuprofeno", "M01AE02"), "other_ingredient", "naproxeno"),
        (("ibuprofeno", "M01AE"), "malformed", ""),
        (("ibuprofeno", "N02AJ08"), "combination", ""),
        (("hioscina", "A03BB01"), "unconfirmed", ""),
        # The text also has the name of zopiclone, which is another ingredient.
        (("eszopiclona", "N05CF01"), "other_ingredient", "zopiclona"),
    ],
)
def test_a_code_that_nothing_confirms_has_a_warning(
    pair: tuple[str, str], warning: str, other: str
) -> None:
    row = make()[pair]

    assert (row.warning, row.other, row.basis) == (warning, other, "")


def test_a_product_with_two_ingredients_or_none_gives_no_code() -> None:
    rows = make()

    assert ("hioscina", "N02AJ08") not in rows
    assert not any(code in ("", "V08AA05") for _id, code in rows)


def test_a_pair_seen_only_in_registrations_held_out_says_so() -> None:
    assert make()["hioscina", "A03BB01"].split == "held_out"


def test_a_code_is_not_learned_from_the_registrations_held_out() -> None:
    held_out = [
        dataclasses.replace(row, held_out_registrations=row.registrations)
        for row in CUM
    ]
    rows = atc.generate(held_out, VARIANTS, SAME_AS)
    (row,) = [row for row in rows if (row.id, row.atc) == ("ibuprofeno", "M01AE02")]

    assert (row.warning, row.other) == ("unconfirmed", "")


def test_a_check_by_hand_takes_away_or_gives_a_warning() -> None:
    checks = [
        Check("hioscina", "A03BB01", "", "", "synonym", "Otro nombre"),
        Check("zopiclona", "N05CF01", "unconfirmed", "", "who", "No está"),
    ]
    rows = make(checks=checks)

    cleared = rows["hioscina", "A03BB01"]
    assert (cleared.warning, cleared.basis) == ("", "synonym")
    assert cleared.note == "Otro nombre"
    assert rows["zopiclona", "N05CF01"].warning == "unconfirmed"


def test_retired_codes_are_marked_and_kept() -> None:
    rows = make(retired={"M01AE02"})

    assert rows["naproxeno", "M01AE02"].retired == "yes"
    assert rows["ibuprofeno", "M01AE01"].retired == "no"


def test_a_reviewed_row_stays_reviewed_until_it_changes() -> None:
    kept = [dataclasses.replace(row, reviewed="yes") for row in make().values()]
    checks = [Check("hioscina", "A03BB01", "", "", "synonym", "Otro nombre")]

    rows = make(kept=kept, checks=checks)

    assert rows["ibuprofeno", "M01AE01"].reviewed == "yes"
    assert rows["hioscina", "A03BB01"].reviewed == "no"


# The files ----------------------------------------------------------------------


def save(path: Path, kind: type, items: list[Any]) -> None:
    path.write_text(ingredients.to_csv(items, kind), encoding="utf-8", newline="")


@pytest.fixture
def folders(tmp_path: Path) -> tuple[Path, Path]:
    """A folder with the lists that `atc` reads, and one with the CUM's codes."""
    folder, source = tmp_path / "ingredients", tmp_path / "sources"
    folder.mkdir()
    source.mkdir()
    rows = [
        Ingredient(name, name.title(), "cum", SAME_AS.get(name, ""), "", "no")
        for name in sorted({*NAMES.values(), "almidon"})
    ]
    save(folder / ingredients.INGREDIENTS, Ingredient, rows)
    save(folder / ingredients.VARIANTS, Variant, VARIANTS)
    save(folder / ingredients.OVERRIDES, ingredients.Override, [])
    save(folder / atc.CHECKS, Check, [])
    save(folder / atc.RETIRED, Retired, [Retired("M01AE02")])
    save(source / "cum_atc.csv", CumAtc, CUM)
    atc.write(folder, source)
    return folder, source


def test_a_list_just_made_has_no_problems(folders: tuple[Path, Path]) -> None:
    assert atc.check(*folders) == []
    assert b"\r" not in (folders[0] / atc.ATC).read_bytes()


Change = Callable[[IngredientAtc], IngredientAtc]


def but(**values: Any) -> Change:
    return lambda row: dataclasses.replace(row, **values)


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (but(warning="", basis=""), "has no warning and nothing says it is right"),
        (but(warning="wrong"), "unknown warning 'wrong'"),
        (but(other="nobody"), "'nobody' is not a current ingredient"),
        (but(other="advil"), "'advil' is not a current ingredient"),
        (but(warning="malformed", other=""), "does not fit the shape of the code"),
        (but(warning="unconfirmed"), "names another ingredient without that"),
        (but(retired="maybe"), "'maybe' should be yes or no"),
        (but(registrations=99), "run `colnorm atc`"),
    ],
)
def test_a_broken_rule_is_reported(
    folders: tuple[Path, Path], change: Change, problem: str
) -> None:
    folder, _source = folders
    rows = [
        change(row) if (row.id, row.atc) == ("ibuprofeno", "M01AE02") else row
        for row in atc.read(folder)
    ]
    save(folder / atc.ATC, IngredientAtc, rows)

    assert any(problem in line for line in atc.check(*folders))


def test_a_repeated_pair_is_reported(folders: tuple[Path, Path]) -> None:
    folder, _source = folders
    rows = atc.read(folder)
    save(folder / atc.ATC, IngredientAtc, [*rows, rows[0]])

    assert any("is repeated" in line for line in atc.check(*folders))


@pytest.mark.parametrize(
    ("row", "problem"),
    [
        (Check("hioscina", "Z01AA01", "", "", "who", "x"), "does not declare the pair"),
        (Check("hioscina", "A03BB01", "wrong", "", "who", "x"), "unknown warning"),
        (Check("hioscina", "A03BB01", "", "", "cum_name", "x"), "unknown basis"),
        (Check("hioscina", "A03BB01", "", "", "who", ""), "gives no evidence"),
        (
            Check("hioscina", "A03BB01", "other_ingredient", "advil", "who", "x"),
            "'advil' is not a current ingredient",
        ),
    ],
)
def test_a_wrong_check_is_reported(
    folders: tuple[Path, Path], row: Check, problem: str
) -> None:
    save(folders[0] / atc.CHECKS, Check, [row])

    assert any(problem in line for line in atc.check(*folders))


def test_two_checks_of_a_pair_are_reported(folders: tuple[Path, Path]) -> None:
    row = Check("hioscina", "A03BB01", "", "", "who", "x")
    save(folders[0] / atc.CHECKS, Check, [row, row])

    assert any("more than one check" in line for line in atc.check(*folders))


def test_a_retired_code_that_nobody_declares_is_reported(
    folders: tuple[Path, Path],
) -> None:
    save(folders[0] / atc.RETIRED, Retired, [Retired("Z01AA01")])

    assert any("Z01AA01: is retired but" in line for line in atc.check(*folders))


def test_a_reviewed_row_is_not_lost(folders: tuple[Path, Path]) -> None:
    folder, source = folders
    rows = [dataclasses.replace(row, reviewed="yes") for row in atc.read(folder)]
    save(folder / atc.ATC, IngredientAtc, rows)
    save(source / "cum_atc.csv", CumAtc, CUM[3:])
    before = (folder / atc.ATC).read_bytes()

    with pytest.raises(AtcError, match="is reviewed and would change"):
        atc.write(folder, source)
    assert (folder / atc.ATC).read_bytes() == before


def test_read_refuses_a_file_with_other_columns(folders: tuple[Path, Path]) -> None:
    folder, _source = folders
    (folder / atc.ATC).write_text("id,code\n", encoding="utf-8")

    with pytest.raises(AtcError, match="the columns should be id, atc,"):
        atc.read(folder)


def test_cli_atc_writes_the_list(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for path in atc.DEFAULT_DIR.iterdir():
        (tmp_path / path.name).write_bytes(path.read_bytes())
    (tmp_path / atc.ATC).unlink()

    assert main(["atc", "--dest", str(tmp_path)]) == 0
    assert (tmp_path / atc.ATC).read_bytes() == (atc.DEFAULT_DIR / atc.ATC).read_bytes()
    assert capsys.readouterr().out.strip().endswith(str(tmp_path / atc.ATC))


def test_cli_atc_needs_the_other_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["atc", "--dest", str(tmp_path)]) == 1
    assert "The ATC codes could not be written" in capsys.readouterr().out


# The list of the package --------------------------------------------------------


@pytest.fixture(scope="module")
def pairs() -> dict[tuple[str, str], IngredientAtc]:
    return {(row.id, row.atc): row for row in atc.read()}


def test_the_package_list_follows_every_rule_and_is_what_the_cum_gives() -> None:
    assert atc.check() == []


def test_no_code_goes_without_a_warning_unless_something_confirms_it(
    pairs: dict[tuple[str, str], IngredientAtc],
) -> None:
    by_hand = {(row.id, row.atc) for row in atc.read_by_hand()[0] if not row.warning}

    for pair, row in pairs.items():
        if not row.warning:
            assert row.basis == "cum_name" or pair in by_hand, pair


# Codes of another substance that the CUM declares. ChEMBL or the WHO's index give
# each of these ingredients another code.
FOREIGN = [
    ("roxadustat", "L02BX03"),
    ("gefapixant", "N02BE01"),
    ("remdesivir", "C01EB16"),
    ("alpelisib", "N05AX13"),
    ("finerenona", "C03DA01"),
    ("clorhexidina", "D06AA04"),
    ("brexpiprazol", "N05AX12"),
    ("afatinib", "L01EL03"),
    ("irinotecan", "L01XX09"),
    ("palbociclib", "L01CD01"),
    ("cilostazol", "C04AX20"),
    ("levoamlodipino", "C08CA01"),
    ("eszopiclona", "N05CF01"),
    # The CUM names these codes like the ingredient, and it is wrong.
    ("propranolol", "D08AX03"),
    ("noretisterona", "G03DC01"),
    ("epinefrina", "B02BC05"),
    ("hidroximetil-nitrofurantoina", "J01XE01"),
    ("ranitidina-bismuto", "A02BA02"),
]


@pytest.mark.parametrize("pair", FOREIGN, ids="-".join)
def test_a_known_code_of_another_substance_has_a_warning(
    pairs: dict[tuple[str, str], IngredientAtc], pair: tuple[str, str]
) -> None:
    assert pairs[pair].warning


def test_the_code_that_the_cum_gives_to_what_has_none_keeps_its_warning(
    pairs: dict[tuple[str, str], IngredientAtc],
) -> None:
    # The CUM declares the code of ioxitalamic acid for 117 ingredients.
    without = [
        each
        for (each, code), row in pairs.items()
        if code == "V08AA05" and not row.warning
    ]

    assert without == ["ioxitalamato-de-meglumina"]


@pytest.mark.parametrize(
    "pair",
    [
        ("ibuprofeno", "M01AE01"),
        ("metronidazol", "P01AB01"),
        ("metronidazol", "J01XD01"),
        ("apixaban", "B01AF02"),
        ("metotrexato", "L01BA01"),
        ("carboximetilcelulosa", "S01XA20"),
    ],
    ids="-".join,
)
def test_a_code_of_the_ingredient_has_no_warning(
    pairs: dict[tuple[str, str], IngredientAtc], pair: tuple[str, str]
) -> None:
    assert not pairs[pair].warning


def test_a_code_that_changed_is_marked(
    pairs: dict[tuple[str, str], IngredientAtc],
) -> None:
    assert pairs["dasatinib", "L01XE06"].retired == "yes"
    assert pairs["ibuprofeno", "M01AE01"].retired == "no"


def test_no_row_is_reviewed_yet(
    pairs: dict[tuple[str, str], IngredientAtc],
) -> None:
    assert {row.reviewed for row in pairs.values()} == {"no"}


def test_the_package_has_no_names_of_the_atc() -> None:
    # The codes come without the WHO's names: the only texts of the lists are ids of
    # ingredients, texts of the composition and notes in Spanish.
    fields = [field.name for kind in atc.FILES.values() for field in _fields(kind)]
    fields += [field.name for field in _fields(CumAtc)]
    assert not {"name", "description", "descripcionatc", "ddd"} & set(fields)

    texts = {row.text for row in ingredients.read()[1]}
    products: list[CumAtc] = sources.read_list(sources.DEFAULT_DEST, "cum_atc.csv")
    for row in products:
        assert set(sources.split_texts(row.named)) <= texts
        assert re.fullmatch(r"[A-Z0-9]*", row.atc)


def _fields(kind: type) -> tuple[dataclasses.Field[Any], ...]:
    return dataclasses.fields(kind)

"""The list of brands.

Most tests build a small list with the rules and the overrides, break one rule
of the list and look for the problem `brands.check` reports. The last tests
check the list the package carries.
"""

import dataclasses
from pathlib import Path
from typing import Any

import pytest

from colombia_medicines_normalizer import brands, ingredients, sources
from colombia_medicines_normalizer.brands import Brand, BrandsError, Override
from colombia_medicines_normalizer.cli import main
from colombia_medicines_normalizer.ingredient_rules import squash
from colombia_medicines_normalizer.ingredients import Variant
from colombia_medicines_normalizer.sources import CumIngredient, CumProduct

TEXTS = [
    CumIngredient("IBUPROFENO", 50, 40, 8),
    CumIngredient("CAFEINA", 50, 40, 8),
    CumIngredient("CAFEÍNA ANHIDRA", 5, 4, 1),
    CumIngredient("ACETAMINOFEN", 50, 40, 8),
    CumIngredient("GELATINA", 5, 5, 0),
    CumIngredient("EXTRACTOS VARIOS", 1, 1, 0),
    CumIngredient("PARACETAMOL", 9, 9, 0),
]
TEXT_OVERRIDES = [
    ingredients.Override("text", "GELATINA", "", "not_active", ""),
    ingredients.Override("text", "EXTRACTOS VARIOS", "", "groups", ""),
]
SYNONYMS = [
    ingredients.Synonym("acetaminofen", "paracetamol", "structure", "", "La misma")
]
PRODUCTS = [
    CumProduct("DOLOFEN® 400 MG TABLETAS", "IBUPROFENO", 5, 0),
    CumProduct("DOLO-FEN 200 MG", "GELATINA; IBUPROFENO", 1, 0),
    CumProduct("DOLOFEN GOTAS", "ACETAMINOFEN", 1, 0),
    CumProduct("DOLOFEN FORTE", "CAFEÍNA ANHIDRA; IBUPROFENO", 2, 0),
    CumProduct("DOLOFEN FORTE CAPSULAS", "CAFEINA; IBUPROFENO", 1, 0),
    CumProduct("HERBAX", "EXTRACTOS VARIOS", 1, 0),
    CumProduct("MISTERIX", "", 1, 0),
    CumProduct("IBUPROFENO 400 MG", "IBUPROFENO", 9, 0),
    CumProduct("IBUPROFENO MIGRANOL", "IBUPROFENO", 1, 0),
    CumProduct("TRIPLE TABLETAS", "ACETAMINOFEN", 1, 0),
]
OVERRIDES = [
    Override("brand", "TRIPLE", "", "Describe el producto"),
    Override("product", "IBUPROFENO MIGRANOL", "MIGRANOL", "Tras el nombre"),
]


def variants() -> list[Variant]:
    return ingredients.generate(TEXTS, TEXT_OVERRIDES)[1]


def write(path: Path, kind: type, items: list[Any]) -> None:
    path.write_text(ingredients.to_csv(items, kind), encoding="utf-8", newline="")


Folders = tuple[Path, Path, Path]


@pytest.fixture
def folders(tmp_path: Path) -> Folders:
    """The folders of a small list that follows every rule."""
    folder, ingredients_dir, source_dir = (
        tmp_path / name for name in ("brands", "ingredients", "sources")
    )
    for path in (folder, ingredients_dir, source_dir):
        path.mkdir()
    write(source_dir / "cum_ingredients.csv", CumIngredient, TEXTS)
    write(source_dir / "cum_products.csv", CumProduct, PRODUCTS)
    write(ingredients_dir / ingredients.OVERRIDES, ingredients.Override, TEXT_OVERRIDES)
    write(ingredients_dir / ingredients.SYNONYMS, ingredients.Synonym, [])
    write(ingredients_dir / ingredients.NAMES, ingredients.Name, [])
    ingredients.write(ingredients_dir, source_dir)
    write(folder / brands.OVERRIDES, Override, OVERRIDES)
    brands.write(folder, ingredients_dir, source_dir)
    return folder, ingredients_dir, source_dir


def change(folder: Path, brand: str, /, **changes: str) -> None:
    """Change the rows of one brand in the list."""
    rows, _overrides = brands.read(folder)
    changed = [
        dataclasses.replace(row, **changes)  # type: ignore[arg-type]
        if row.brand == brand
        else row
        for row in rows
    ]
    assert changed != rows
    write(folder / brands.BRANDS, Brand, changed)


# Making the list ----------------------------------------------------------------


def test_each_brand_has_a_row_for_each_set_of_ingredients() -> None:
    made = brands.generate(PRODUCTS, variants(), OVERRIDES)

    assert made == [
        # The spelling is the one most registrations use. A brand with two sets
        # of ingredients does not say what a product has.
        Brand("DOLOFEN", "acetaminofen", 1, "ambiguous", "train", "", "no"),
        Brand("DOLOFEN", "ibuprofeno", 6, "ambiguous", "train", "", "no"),
        Brand("DOLOFEN FORTE", "cafeina+ibuprofeno", 3, "", "train", "", "no"),
        # A text that names no single ingredient leaves the row incomplete.
        Brand("HERBAX", "", 1, "incomplete", "train", "", "no"),
        Brand("MIGRANOL", "ibuprofeno", 1, "", "train", "Tras el nombre", "no"),
        Brand("MISTERIX", "", 1, "incomplete", "train", "", "no"),
    ]


def test_the_names_of_one_substance_are_one_ingredient() -> None:
    products = [
        CumProduct("DOLOFEN", "ACETAMINOFEN", 1, 0),
        CumProduct("DOLOFEN TABLETAS", "PARACETAMOL", 2, 0),
    ]

    made = brands.generate(
        products, variants(), current={"acetaminofen": "paracetamol"}
    )

    assert made == [Brand("DOLOFEN", "paracetamol", 3, "", "train", "", "no")]


def test_an_override_takes_a_brand_away() -> None:
    without = brands.generate(PRODUCTS, variants())

    assert "TRIPLE" in {row.brand for row in without}


def test_the_brand_keeps_the_enye_and_the_hyphen_of_the_names() -> None:
    products = [
        CumProduct("DOLO - FEN JARABE NIÑOS", "IBUPROFENO", 1, 0),
        CumProduct("PEÑAFLOR NIÑOSJARABE", "IBUPROFENO", 1, 0),
        CumProduct("PIRE - FEN 400 MG", "IBUPROFENO", 1, 0),
        CumProduct("PIRE-FEN 600 MG", "IBUPROFENO", 1, 0),
    ]

    made = brands.generate(products, variants())

    # Two spellings used as much: the one with the hyphen stays.
    assert [row.brand for row in made] == ["DOLO FEN", "PEÑAFLOR NIÑOS", "PIRE-FEN"]


def test_a_row_says_when_only_registrations_held_out_have_it() -> None:
    products = [
        CumProduct("DOLOFEN", "IBUPROFENO", 3, 1),
        CumProduct("DOLOFEN TABLETAS", "IBUPROFENO", 1, 1),
        CumProduct("DOLOFEN", "ACETAMINOFEN", 2, 2),
    ]

    made = brands.generate(products, variants())

    # The registrations held out count, and can make a brand ambiguous.
    assert made == [
        Brand("DOLOFEN", "acetaminofen", 2, "ambiguous", "held_out", "", "no"),
        Brand("DOLOFEN", "ibuprofeno", 4, "ambiguous", "train", "", "no"),
    ]


def test_the_rules_learn_nothing_from_the_registrations_held_out() -> None:
    texts = ["IBUPROFENO", "ACETAMINOFEN", "CAFEINA", "CAFEINA; IBUPROFENO"]
    names = ["IBUPROFENO", "ACETAMINOFEN", "CAFEINA", "CAFEINA"]
    pairs = list(zip(names, texts, strict=True))
    train = [CumProduct(f"{name} ZUTANO", text, 1, 0) for name, text in pairs]
    apart = [CumProduct(f"{name} ZUTANO", text, 1, 1) for name, text in pairs]
    asked = CumProduct("ZUTANO IBUPROFENO", "IBUPROFENO", 1, 0)

    # A word next to four sets of ingredients is a company, not a brand.
    assert brands.read_products([asked, *train], variants())[0] == ""
    assert brands.read_products([asked, *apart], variants())[0] == "ZUTANO"


def test_the_order_of_the_products_does_not_matter() -> None:
    assert brands.generate(PRODUCTS[::-1], variants()) == brands.generate(
        PRODUCTS, variants()
    )


# What a person reviewed ---------------------------------------------------------


def test_a_reviewed_row_stays_reviewed(folders: Folders) -> None:
    folder, *_ = folders
    change(folder, "MIGRANOL", reviewed="yes")

    assert brands.check(*folders) == []
    brands.write(*folders)
    rows, _overrides = brands.read(folder)
    assert [row.brand for row in rows if row.reviewed == "yes"] == ["MIGRANOL"]


def test_a_row_stays_reviewed_when_only_its_signs_change(folders: Folders) -> None:
    folder, *_ = folders
    change(folder, "MIGRANOL", brand="MIGRA-NOL", reviewed="yes")

    brands.write(*folders)

    rows, _overrides = brands.read(folder)
    assert [row.brand for row in rows if row.reviewed == "yes"] == ["MIGRANOL"]


def test_a_row_stays_reviewed_when_its_ingredient_gets_a_current_name(
    folders: Folders,
) -> None:
    folder, ingredients_dir, source_dir = folders
    rows, _overrides = brands.read(folder)
    write(
        folder / brands.BRANDS,
        Brand,
        [
            dataclasses.replace(row, reviewed="yes")
            if row.ingredients == "acetaminofen"
            else row
            for row in rows
        ],
    )
    write(ingredients_dir / ingredients.SYNONYMS, ingredients.Synonym, SYNONYMS)
    ingredients.write(ingredients_dir, source_dir)

    brands.write(*folders)

    after, _overrides = brands.read(folder)
    assert [(row.brand, row.ingredients) for row in after if row.reviewed == "yes"] == [
        ("DOLOFEN", "paracetamol")
    ]


def test_a_reviewed_row_that_the_rules_no_longer_give_stops_the_command(
    folders: Folders,
) -> None:
    folder, *_ = folders
    change(folder, "MIGRANOL", reviewed="yes")
    write(folder / brands.OVERRIDES, Override, OVERRIDES[:1])
    before = (folder / brands.BRANDS).read_bytes()
    problem = (
        "MIGRANOL (ibuprofeno): reviewed, but the rules or the CUM no longer give it"
    )

    assert brands.check(*folders) == [problem]
    with pytest.raises(BrandsError) as error:
        brands.write(*folders)

    assert error.value.problems == (problem,)
    assert (folder / brands.BRANDS).read_bytes() == before


# The rules of the list ----------------------------------------------------------


def test_a_list_that_follows_every_rule_has_no_problems(folders: Folders) -> None:
    assert brands.check(*folders) == []


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"flag": "odd"}, "HERBAX: unknown flag 'odd'"),
        ({"split": "test"}, "HERBAX: unknown split 'test'"),
        ({"reviewed": "si"}, "HERBAX: reviewed should be yes or no"),
        ({"note": "x"}, "brands.csv: is not what the rules and overrides give"),
    ],
)
def test_a_broken_row_is_reported(
    folders: Folders, changes: dict[str, str], problem: str
) -> None:
    change(folders[0], "HERBAX", **changes)

    (found,) = brands.check(*folders)
    assert found.startswith(problem)


@pytest.mark.parametrize(
    ("override", "problem"),
    [
        (Override("word", "A", "", ""), "'A': unknown scope 'word'"),
        (Override("brand", "TRI-PLE", "", ""), "has more than one override"),
        (Override("brand", "X", "Marca", ""), "should be in plain capitals"),
    ],
)
def test_a_broken_override_is_reported(
    folders: Folders, override: Override, problem: str
) -> None:
    write(folders[0] / brands.OVERRIDES, Override, [*OVERRIDES, override])

    assert any(problem in line for line in brands.check(*folders))


def test_read_refuses_a_file_with_other_columns(folders: Folders) -> None:
    folder, *_ = folders
    (folder / brands.BRANDS).write_text("marca\n", encoding="utf-8")

    with pytest.raises(BrandsError, match="the columns should be brand, ingredients"):
        brands.read(folder)


# The list the package carries ---------------------------------------------------


@pytest.fixture(scope="module")
def package() -> tuple[list[Brand], list[Override]]:
    return brands.read()


def test_the_package_list_follows_every_rule_and_is_what_the_rules_give() -> None:
    assert brands.check() == []


def test_every_ingredient_of_a_brand_is_in_the_list_of_ingredients(
    package: tuple[list[Brand], list[Override]],
) -> None:
    rows, _overrides = package
    made, _variants, _ = ingredients.read()
    # Only current ids: a brand never has the old name of an ingredient.
    known = {row.id for row in made if not row.same_as}

    named = {name for row in rows for name in row.ingredients.split("+") if name}
    assert named <= known


def test_a_brand_with_several_sets_of_ingredients_says_so(
    package: tuple[list[Brand], list[Override]],
) -> None:
    rows, _overrides = package
    seen: dict[str, list[Brand]] = {}
    for row in rows:
        seen.setdefault(squash(row.brand), []).append(row)

    for same in seen.values():
        assert len({row.brand for row in same}) == 1, same[0].brand
        assert len({(row.ingredients, row.flag) for row in same}) == len(same)
        assert all((row.flag == "") == (len(same) == 1) for row in same) or any(
            row.flag == "incomplete" for row in same
        ), same[0].brand


def test_every_override_changes_what_the_rules_read(
    package: tuple[list[Brand], list[Override]],
) -> None:
    _rows, overrides = package
    products: list[CumProduct] = sources.read_list(
        sources.DEFAULT_DEST, "cum_products.csv"
    )
    _made, known, _ = ingredients.read()
    read = brands.read_products(products, known)
    names = {squash(brand) for brand in read}
    whole = dict(zip((row.product for row in products), read, strict=True))

    for row in overrides:
        if row.scope == "brand":
            assert squash(row.text) in names, row.text
        else:
            assert whole[row.text] != row.brand, row.text


# The command --------------------------------------------------------------------


def test_cli_brands_writes_the_list(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = brands.DEFAULT_DIR
    overrides = (source / brands.OVERRIDES).read_bytes()
    (tmp_path / brands.OVERRIDES).write_bytes(overrides)

    code = main(["brands", "--dest", str(tmp_path)])

    assert code == 0
    rows = len(brands.read(source)[0])
    path = tmp_path / brands.BRANDS
    assert capsys.readouterr().out == f"Wrote {rows} rows to {path}\n"


def test_cli_brands_needs_the_overrides(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["brands", "--dest", str(tmp_path)])

    assert code == 1
    assert "could not be written" in capsys.readouterr().out

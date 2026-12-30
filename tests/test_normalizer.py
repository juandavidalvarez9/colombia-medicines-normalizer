"""Tests of the normalizer. The texts are not of the labelled set."""

import pytest

from colombia_medicines_normalizer import brands, ingredients, labelling
from colombia_medicines_normalizer.ingredient_rules import plain, squash
from colombia_medicines_normalizer.normalizer import Lists, Normalizer, normalize


def read(text: str) -> list[str]:
    """Each component as "loratadina written 10 mg"."""
    return [
        " ".join(
            filter(
                None,
                (each.ingredient, each.found, each.amount, each.unit)
                + (("=", each.reference_amount) if each.reference_amount else ()),
            )
        )
        for each in normalize(text).components
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("LORATADINA 10 MG TABLETAS", ["loratadina written 10 mg"]),
        ("ACETAMINOFEN 500 MG", ["paracetamol written 500 mg"]),
        ("TRAMADOL CLORHIDRATO 50MG", ["tramadol written 50 mg"]),
        ("VALPROICO ACIDO 250 MG", ["acido-valproico written 250 mg"]),
        ("AGUA OXIGENADA 3%", ["peroxido-de-hidrogeno written 3 %"]),
        ("MELOXICAMMK 7.5 MG", ["meloxicam written 7.5 mg"]),
        ("DEXTRANO 70", ["dextrano-70 written"]),
        (
            "GLUCOSAMINA 500 MG/ CONDROITINA 400 MG",
            ["glucosamina written 500 mg", "condroitina written 400 mg"],
        ),
        (
            "HIDROXIDO DE ALUMINIO Y MAGNESIO",
            ["hidroxido-de-aluminio written", "hidroxido-de-magnesio written"],
        ),
        (
            "TEOFILINA CLORURO DE AMONIO",
            ["teofilina written", "cloruro-de-amonio written"],
        ),
        ("MEZCLA HELIO-OXIGENO", ["helio written", "oxigeno written"]),
        # What a medicine is mixed in or tastes of is not its ingredient.
        ("LORATADINA JARABE SABOR A MENTA", ["loratadina written"]),
        ("DOPAMINA EN DEXTROSA 5 %", ["dopamina written"]),
    ],
)
def test_the_ingredients_that_a_name_says(text: str, expected: list[str]) -> None:
    assert read(text) == expected


def test_a_brand_says_its_ingredient_and_that_it_is_the_brand() -> None:
    found = normalize("NORVAS ® 10 MG TABLETAS")
    (one,) = found.components
    assert (one.ingredient, one.name, one.found) == (
        "amlodipino",
        "Amlodipino",
        "brand",
    )
    assert (one.amount, one.unit) == ("10", "mg")
    assert (found.form, found.form_name, found.brand) == (
        "tableta",
        "Tableta",
        "NORVAS",
    )
    assert found.missing == {}


def test_a_brand_with_several_compositions_is_not_guessed() -> None:
    found = normalize("ACTRON 400 MG CAPSULAS")
    assert [each.ingredient for each in found.components] == [""]
    assert found.missing == {"ingredient": "ambiguous_brand"}


def test_a_brand_does_not_say_which_amount_is_whose() -> None:
    found = normalize("ZETIROL S 10 MG/40 MG TABLETAS")
    assert read("ZETIROL S 10 MG/40 MG TABLETAS") == [
        "ezetimiba brand",
        "simvastatina brand",
        "10 mg",
        "40 mg",
    ]
    assert found.missing == {"strength": "not_paired"}


@pytest.mark.parametrize(
    ("text", "missing"),
    [
        (
            "XQZWWW",
            {
                "ingredient": "unknown_brand",
                "strength": "not_written",
                "form": "not_written",
            },
        ),
        ("", dict.fromkeys(("ingredient", "strength", "form"), "not_written")),
        ("LORATADINA GOTAS 1 MG/ML", {"form": "not_in_list"}),
    ],
)
def test_what_is_missing_has_a_reason(text: str, missing: dict[str, str]) -> None:
    assert normalize(text).missing == missing


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "ESCITALOPRAM OXALATO 12.78 MG EQUIVALENTE A 10 MG DE ESCITALOPRAM BASE",
            ["escitalopram written 12.78 mg = 10"],
        ),
        (
            "CEFALEXINA MONOHIDRATO EQUIVALENTE A 500.00 MG DE CEFALEXINA BASE",
            ["cefalexina written = 500"],
        ),
        (
            "LORAZEPAM MICRONIZADO EQUIVALENTE A LORAZEPAM 2",
            ["lorazepam written = 2"],
        ),
        ("CEFIXIMA TRIHIDRATO (EQUIVALENTE A CEFIXIMA)", ["cefixima written"]),
    ],
)
def test_a_raw_material_has_two_sides(text: str, expected: list[str]) -> None:
    assert read(text) == expected


def test_a_raw_material_that_names_nothing_is_empty() -> None:
    found = normalize("EQUIVALENTE A")
    assert found.components == ()
    assert set(found.missing) == {"ingredient", "strength", "form"}


def test_without_the_held_out_rows_nothing_of_them_is_known() -> None:
    lists = Lists.load(held_out=False)
    whole = Lists.load()
    rows = brands.read()[0]
    apart = {squash(row.brand) for row in rows if row.split == "held_out"}
    apart -= {squash(row.brand) for row in rows if row.split == "train"}
    assert apart
    assert apart.isdisjoint(lists.brands)
    assert apart <= set(whole.brands)
    texts = {row.text for row in ingredients.read()[1] if row.split == "held_out"}
    only = {squash(text) for text in texts} - {
        squash(row.text) for row in ingredients.read()[1] if row.split == "train"
    }
    assert only.isdisjoint(lists.texts)


def test_every_id_of_the_lists_is_a_current_ingredient() -> None:
    listed = ingredients.read()[0]
    current = {row.id for row in listed if not row.same_as}
    lists = Lists.load()
    # Some texts lead to no ingredient on purpose, and have an empty id.
    assert set(lists.names.values()) - {""} <= current
    for brand, sets in lists.brands.items():
        assert frozenset[str]().union(*sets) <= current, brand


def test_no_text_of_these_tests_is_of_the_labelled_set() -> None:
    # The rules are not adjusted with the 300, and neither are their tests.
    from tests import test_form_rules, test_strengths

    secret = {plain(row.text) for row in labelling.read(labelling.DESCRIPTIONS)}
    used: set[str] = set()
    for module in (test_strengths, test_form_rules):
        for name, value in vars(module).items():
            if name.startswith("test_"):
                for mark in getattr(value, "pytestmark", ()):
                    used |= {plain(str(case[0])) for case in mark.args[1]}
    assert used
    assert used.isdisjoint(secret)


def test_the_same_lists_give_the_same_answer() -> None:
    lists = Lists.load(held_out=False)
    text = "AMOXICILINA 250 MG/5 ML POLVO PARA SUSPENSION ORAL"
    assert Normalizer(lists).normalize(text) == Normalizer(lists).normalize(text)

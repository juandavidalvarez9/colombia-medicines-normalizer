"""Tests of the normalizer. The texts are of neither labelled set."""

import pytest

from colombia_medicines_normalizer import brands, ingredients, labelling
from colombia_medicines_normalizer.ingredient_rules import plain, squash
from colombia_medicines_normalizer.normalizer import Lists, Normalizer, normalize

READ_BOTH = ["codeina written 8 mg", "cafeina written 65 mg"]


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
        # Each one keeps its amount, because "1U" is not a third nor a fourth one.
        (
            "CODEINA + ACETAMINOFEN 8mg/1U + 1g/1U TABLETA",
            ["codeina written 8 mg", "paracetamol written 1 g"],
        ),
        # What a medicine is mixed in or tastes of is not its ingredient.
        ("LORATADINA JARABE SABOR A MENTA", ["loratadina written"]),
        ("DOPAMINA EN DEXTROSA 5 %", ["dopamina written"]),
        ("DEXTROSA EN AGUA DESTILADA 10%", ["glucosa written 10 %"]),
        (
            "METOCLOPRAMIDA 10 MG / 100 ML DE SODIO CLORURO AL 0.9 %",
            ["metoclopramida written 10 mg"],
        ),
        (
            "CLORURO DE POTASIO EN DEXTROSA 5% 40 MEQ/L",
            ["cloruro-de-potasio written 40 meq"],
        ),
        # Misspelled or in English, when it is one letter away from one name.
        ("PIROXICAN 20 MG", ["piroxicam written 20 mg"]),
        ("ESPIRONALACTONA 25 MG", ["espironolactona written 25 mg"]),
        ("METHYLPREDNISOLONE 500 MG", ["metilprednisolona written 500 mg"]),
        ("HALOTHANE", ["halotano written"]),
        ("STREPTOMICINA 1 G", ["estreptomicina written 1 g"]),
        # Not a misspelling: it has the sign of a brand, or is short.
        ("PIROXICAN® 20 MG", ["20 mg"]),
        ("CLORITO 20 MG", ["20 mg"]),
        # Glued to what goes before.
        ("RN-ACETILCISTEINA 100 MG", ["acetilcisteina written 100 mg"]),
        # The first word is the ingredient, though elsewhere it is a salt.
        ("PROCAINA AL 1%", ["procaina written 1 %"]),
        ("PENICILINA G PROCAINA", ["bencilpenicilina written"]),
        ("MARCA TOXINA BOTULINICA TIPO A", ["toxina-botulinica-tipo-a written"]),
        (
            "HIDROXIDO DE ALUMINIO MAS MAGNESIO",
            ["hidroxido-de-aluminio written", "hidroxido-de-magnesio written"],
        ),
        # Several phosphates are not potassium.
        ("FOSFATOS DE POTASIO", []),
        # An isotope is another ingredient.
        ("YODURO DE SODIO NA131I SOLUCION", ["yoduro-de-sodio-i-131 written"]),
        ("YODURO DE SODIO I-131", ["yoduro-de-sodio-i-131 written"]),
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


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ZITROMAXPOLVO PARA SUSPENSION", ("ZITROMAX", "polvo-para-suspension")),
        ("DIFAST FTABLETAS", ("DIFAST F", "tableta")),
        ("DIFAST F-TABLETAS", ("DIFAST F", "tableta")),
        ("INTRATECT ® X 100 ML", ("INTRATECT", "")),
        ("GAVISCON ® LIQUIDO", ("GAVISCON", "liquido")),
        ("PISACAINA AL 2%", ("PISACAINA", "")),
        ("SIN-ATEROL 20 MG", ("SIN-ATEROL", "")),
    ],
)
def test_the_brand_ends_where_it_says_no_more(
    text: str, expected: tuple[str, str]
) -> None:
    found = normalize(text)
    assert (found.brand, found.form) == expected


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
    ("text", "expected"),
    [
        # A substance that the lists do not have takes its place too.
        (
            "XQZWINA 1 MG + SULFADIAZINA DE PLATA 1 G CREMA",
            ["sulfadiazina-de-plata written 1 g", "1 mg"],
        ),
        ("XQZWINA + CODEINA 500 MG + 8 MG", ["codeina written 8 mg", "500 mg"]),
        ("XQZWINA/CODEINA 500/8 MG", ["codeina written 8 mg", "500 mg"]),
        ("XQZWINA CODEINA 500/8 MG", ["codeina written", "500 mg", "8 mg"]),
        ("XQZWINA 500 MG Y CODEINA 8 MG", ["codeina written 8 mg", "500 mg"]),
        ("XQZWINA 500 MG + 8 MG CODEINA", ["codeina written 8 mg", "500 mg"]),
        ("CODEINA + XQZWINA 8 MG + 500 MG", ["codeina written 8 mg", "500 mg"]),
        ("CODEINA 8 MG + XQZWINA 500 MG", ["codeina written 8 mg", "500 mg"]),
        (
            "CODEINA + XQZWINA + CAFEINA 8 MG + 500 MG + 65 MG",
            ["codeina written 8 mg", "cafeina written 65 mg", "500 mg"],
        ),
        (
            "CODEINA 8 MG, XQZWINA 500 MG, CAFEINA 65 MG",
            ["codeina written 8 mg", "cafeina written 65 mg", "500 mg"],
        ),
        (
            "XQZWINA 500 MG + CODEINA 8 MG + CAFEINA",
            ["codeina written 8 mg", "cafeina written", "500 mg"],
        ),
        # What a mixture has in all is of none of its substances.
        (
            "CODEINA + CAFEINA 3 G POLVO",
            ["codeina written", "cafeina written", "3 g"],
        ),
        ("CODEINA + XQZWINA 3 G POLVO", ["codeina written", "3 g"]),
        ("XQZWINA 2 % CON CODEINA", ["codeina written", "2 %"]),
        ("XQZWINA 500 MG + CODEINA", ["codeina written", "500 mg"]),
        # The brand has another substance, and the amount before is of that one.
        (
            "ROXICAINA 2% EPINEFRINA",
            ["epinefrina written", "lidocaina brand", "2 %"],
        ),
        ("XQZWINA 2% EPINEFRINA 1:80.000", ["epinefrina written", "2 %"]),
        # The amounts of a mixture that says its substances again.
        (
            "CODEINA/CAFEINA 8 MG DE CODEINA Y 65 MG DE CAFEINA",
            READ_BOTH,
        ),
        ("XQZWIL CAFEINA (CODEINA 8 MG + CAFEINA 65 MG)", READ_BOTH[::-1]),
        # One substance said in two ways.
        (
            "ZINC (COMO SULFATO DE ZINC 37 MG)",
            ["zinc written", "sulfato-de-zinc written 37 mg"],
        ),
        ("OMEGA 3 (XQZ + WXQ) 500 MG", ["omega-3 written 500 mg"]),
        # What does not take the place of a substance.
        ("CODEINA 100 DOSIS C/U ENTREGA 8 MG", ["codeina written 8 mg"]),
        ("CODEINA 8 MG + XQZWINA", ["codeina written 8 mg"]),
        ("CODEINA TABLETAS / CAPSULAS 8 MG", ["codeina written 8 mg"]),
        ("XQZWIL (CODEINA + CAFEINA) 8/65 MG", READ_BOTH),
        ("XQZWIL CODEINA + CAFEINA 8 MG + 65 MG", READ_BOTH),
        ("XQZWIL 8/65 MG TABLETAS (CODEINA + CAFEINA)", READ_BOTH),
        ("XQZWIL 8 MG CODEINA TABLETAS", ["codeina written 8 mg"]),
    ],
)
def test_an_amount_goes_only_with_its_own_substance(
    text: str, expected: list[str]
) -> None:
    assert read(text) == expected
    alone = any(each[0].isdigit() for each in expected)
    assert (normalize(text).missing.get("strength") == "not_paired") == alone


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
        ("LORATADINA PARA INFUSION 1 MG/ML", {"form": "not_in_list"}),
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


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # The name is the one after it, which is how the medicine is known.
        ("ACETATO DE DL-ALFATOCOFERILO EQUIVALENTE A VITAMINA E", "vitamina-e"),
        ("ALFATOCOFEROL EQUIVALENTE A VITAMINA E", "vitamina-e"),
        ("GRANULADO XYZ 300 MG EQUIVALENTE A 100 MG DE ACETAMINOFEN", "paracetamol"),
        ("GEL PRENSADO EQUIVALENTE A HIDROXIDO DE MAGNESIO", "hidroxido-de-magnesio"),
        ("LORAZEPAN PELLETS EQUIVALENTE ADE LORAZEPAM 2 MG", "lorazepam"),
        # What comes after is only a part of it, or says less.
        ("SULFATO FERROSO EQUIVALENTE A HIERRO ELEMENTAL", "sulfato-ferroso"),
        (
            "FOSFATO TRIBASICO DE CALCIO EQUIVALENTE A FOSFORO",
            "fosfato-tribasico-de-calcio",
        ),
        ("ACETILCISTEINA EQUIVALENTE A CISTEINA", "acetilcisteina"),
        ("COLECALCIFEROL EQUIVALENTE A VITAMINA D", "colecalciferol"),
        ("INSULINA GLARGINA EQUIVALENTE A INSULINA", "insulina-glargina"),
        (
            "EXTRACTO SECO DE VALERIANA EQUIVALENTE A VALERIANA",
            "extracto-seco-de-valeriana",
        ),
        # What comes after is no ingredient of the list.
        ("AMOXICILINA TRIHIDRATO EQUIVALENTE A 500 MG BASE ANHIDRA", "amoxicilina"),
    ],
)
def test_the_two_sides_can_have_different_names(text: str, expected: str) -> None:
    (one,) = normalize(text).components
    assert one.ingredient == expected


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


@pytest.mark.parametrize("name", labelling.SETS)
def test_no_text_of_these_tests_is_of_a_labelled_set(name: str) -> None:
    from tests import test_form_rules, test_normalizer, test_strengths

    folder, _ = labelling.SETS[name]
    secret = {plain(row.text) for row in labelling.read(labelling.DESCRIPTIONS, folder)}
    used: set[str] = set()
    for module in (test_strengths, test_form_rules, test_normalizer):
        for test, value in vars(module).items():
            if test.startswith("test_"):
                for mark in getattr(value, "pytestmark", ()):
                    used |= {plain(str(case[0])) for case in mark.args[1]}
    assert used
    # Only what both have, so that a failure does not show the labelled texts.
    shared = used & secret
    assert not shared


def test_the_same_lists_give_the_same_answer() -> None:
    lists = Lists.load(held_out=False)
    text = "AMOXICILINA 250 MG/5 ML POLVO PARA SUSPENSION ORAL"
    assert Normalizer(lists).normalize(text) == Normalizer(lists).normalize(text)

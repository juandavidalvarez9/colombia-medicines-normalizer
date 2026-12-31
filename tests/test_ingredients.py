"""The list of active ingredients.

Most tests build a small list with the rules and the overrides, break one rule
of the list and look for the problem `ingredients.check` reports. The last
tests check the list the package carries.
"""

import dataclasses
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from colombia_medicines_normalizer import ingredients, sources
from colombia_medicines_normalizer.cli import main
from colombia_medicines_normalizer.ingredient_rules import squash
from colombia_medicines_normalizer.ingredients import (
    Code,
    Ingredient,
    IngredientsError,
    Name,
    Override,
    Synonym,
    Variant,
)
from colombia_medicines_normalizer.sources import CumIngredient

CUM = [
    CumIngredient("IBUPROFENO", 50, 40, 8),
    CumIngredient("ÁCIDO FÓLICO", 40, 30, 6),
    CumIngredient("ÁCIDO FÓLICO USP", 4, 3, 1),
    CumIngredient("ACIDO FOLICO", 40, 30, 6),
    CumIngredient("LOSARTAN POTASICO 50 MG", 20, 20, 4),
    CumIngredient("IBUPROFEN", 3, 3, 0),
    CumIngredient("EXCESO 6.0%", 2, 2, 0),
    CumIngredient("LOZARTAN", 1, 1, 1),
    CumIngredient("RP287-953", 1, 1, 0),
    CumIngredient("FOLACINA", 5, 5, 0),
]
OVERRIDES = [
    Override("name", "IBUPROFEN", "ibuprofeno", "", "Nombre en inglés"),
    Override("name", "LOZARTAN", "losartan", "typo", ""),
    Override("text", "RP287-953", "", "unclear", "Código interno"),
]
SYNONYMS = [Synonym("folacina", "acido-folico", "structure", "", "La misma")]
NAMES = [Name("losartan", "Losartán", "chembl", "")]
CODES = [
    Code("acido-folico", "935E97BOY8", "935E97BOY8", "structure", "X1", "", "no"),
    Code("losartan", "JMS50MPO89", "", "translated_name", "", "", "no"),
]


def write(path: Path, kind: type, items: list[Any]) -> None:
    path.write_text(ingredients.to_csv(items, kind), encoding="utf-8", newline="")


@pytest.fixture
def folders(tmp_path: Path) -> tuple[Path, Path]:
    """A folder with a small list that follows every rule, and its source."""
    folder, source_dir = tmp_path / "ingredients", tmp_path / "sources"
    folder.mkdir()
    source_dir.mkdir()
    write(source_dir / "cum_ingredients.csv", CumIngredient, CUM)
    write(folder / ingredients.OVERRIDES, Override, OVERRIDES)
    write(folder / ingredients.SYNONYMS, Synonym, SYNONYMS)
    write(folder / ingredients.NAMES, Name, NAMES)
    write(folder / ingredients.CODES, Code, CODES)
    ingredients.write(folder, source_dir)
    return folder, source_dir


CODE_FILE = ingredients.CODES
Change = Callable[..., list[str]]


@pytest.fixture
def check_with(folders: tuple[Path, Path]) -> Change:
    """Change one field of one row of a file and check the list."""
    folder, source_dir = folders

    def run(file: str, key: str, **changes: str) -> list[str]:
        kind = ingredients.FILES[file]
        made, variants, overrides = ingredients.read(folder)
        synonyms, names = ingredients.read_synonyms(folder)
        lists: dict[str, list[Any]] = {
            ingredients.INGREDIENTS: made,
            ingredients.VARIANTS: variants,
            ingredients.OVERRIDES: overrides,
            ingredients.SYNONYMS: synonyms,
            ingredients.NAMES: names,
            ingredients.CODES: ingredients.read_codes(folder),
        }
        rows = lists[file]
        changed = [
            dataclasses.replace(row, **changes)
            if key in dataclasses.astuple(row)[:2]
            else row
            for row in rows
        ]
        assert changed != rows
        write(folder / file, kind, changed)
        return ingredients.check(folder, source_dir)

    return run


# Making the list ----------------------------------------------------------------


def test_the_rules_and_the_overrides_make_the_list() -> None:
    made, variants = ingredients.generate(CUM, OVERRIDES)

    assert made == [
        Ingredient("acido-folico", "Ácido fólico", "cum", "", "", "no"),
        Ingredient("folacina", "Folacina", "cum", "", "", "no"),
        Ingredient("ibuprofeno", "Ibuprofeno", "cum", "", "", "no"),
        Ingredient("losartan", "Losartán", "cum", "", "", "no"),
    ]
    by_text = {row.text: row for row in variants}
    assert [row.text for row in variants] == sorted(row.text for row in CUM)
    assert by_text["LOSARTAN POTASICO 50 MG"] == Variant(
        text="LOSARTAN POTASICO 50 MG",
        ingredient="losartan",
        declared="LOSARTAN POTASICO",
        salt="POTASICO",
        reference="",
        stated_amount="50",
        stated_unit="mg",
        amount_of="declared",
        method="rule",
        flag="",
        split="train",
        note="",
        reviewed="no",
    )
    assert by_text["IBUPROFEN"].ingredient == "ibuprofeno"
    assert by_text["IBUPROFEN"].method == "manual"
    assert by_text["LOZARTAN"].flag == "typo"
    assert by_text["LOZARTAN"].note == "El CUM escribe LOZARTAN"
    assert by_text["RP287-953"].flag == "unclear"
    assert by_text["RP287-953"].ingredient == ""


def test_a_text_only_in_held_out_registrations_is_held_out() -> None:
    _made, variants = ingredients.generate(CUM, OVERRIDES)

    assert [row.text for row in variants if row.split == "held_out"] == ["LOZARTAN"]


def test_held_out_registrations_do_not_change_what_the_rules_know() -> None:
    texts = [
        CumIngredient("CLINDAMICINA", 90, 90, 90),
        CumIngredient("CLINDAMIICINA", 1, 1, 0),
    ]

    _made, variants = ingredients.generate(texts)

    # Every registration with the right spelling is held out, so nothing says
    # that the other one is a typo.
    assert [row.flag for row in variants] == ["", ""]


def test_the_order_of_the_texts_does_not_matter() -> None:
    assert ingredients.generate(CUM[::-1], OVERRIDES[::-1]) == ingredients.generate(
        CUM, OVERRIDES
    )


def test_texts_that_read_the_same_agree() -> None:
    texts = [
        CumIngredient("OXITOCINA (SINTETICA)", 9, 9, 0),
        CumIngredient("OXITOCINA SINTETICA", 1, 1, 0),
        CumIngredient("OXITOCINA", 50, 50, 0),
    ]

    made, variants = ingredients.generate(texts)

    assert [row.id for row in made] == ["oxitocina"]
    assert {row.ingredient for row in variants} == {"oxitocina"}


def test_a_name_no_text_spells_right_comes_from_the_override() -> None:
    made, _variants = ingredients.generate(
        [CumIngredient("SOMASTATINA", 1, 1, 0)],
        [Override("name", "SOMASTATINA", "somatostatina", "typo", "")],
    )

    assert made == [Ingredient("somatostatina", "Somatostatina", "cum", "", "", "no")]


def test_a_compound_from_an_override_keeps_its_salt_only_in_its_name() -> None:
    row = Override("text", "CROMIO CLORURO", "cloruro-de-cromo", "", "Otro nombre")
    _made, variants = ingredients.generate(
        [CumIngredient("CROMIO CLORURO", 1, 1, 0)], [row]
    )

    assert variants[0].ingredient == "cloruro-de-cromo"
    assert variants[0].salt == ""


def test_an_id_stays_when_another_spelling_becomes_the_usual() -> None:
    before = [Ingredient("n-acetilcisteina", "N-acetilcisteina", "cum", "", "", "no")]

    made, _variants = ingredients.generate(
        [CumIngredient("N ACETILCISTEINA", 5, 5, 0)], (), (before, [])
    )

    assert [(row.id, row.name) for row in made] == [
        ("n-acetilcisteina", "N acetilcisteína")
    ]


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("VITAMINA E", "Vitamina E"),
        ("VITAMINA B12", "Vitamina B12"),
        ("FACTOR VIII", "Factor VIII"),
        ("CARBÓN Y ZINC", "Carbón y zinc"),
        ("TELMISARTAN", "Telmisartán"),
        ("BUPIVACAINA", "Bupivacaína"),
        ("ACIDO TRANEXAMICO", "Acido tranexámico"),
        ("RETINOICO", "Retinoico"),
        ("MOLIBDATO DE SODIO 99MO", "Molibdato de sodio Mo-99"),
    ],
)
def test_names_are_written_as_people_read_them(text: str, name: str) -> None:
    texts = [CumIngredient(text, 1, 1, 0), CumIngredient(f"{text} 5%", 1, 1, 0)]

    made, _variants = ingredients.generate(texts)

    assert [row.name for row in made] == [name]


# What a person reviewed ---------------------------------------------------------


def test_a_reviewed_row_stays_and_a_rule_that_changes_it_is_reported(
    folders: tuple[Path, Path], check_with: Change
) -> None:
    folder, source_dir = folders

    problems = check_with(
        ingredients.VARIANTS, "IBUPROFEN", ingredient="losartan", reviewed="yes"
    )

    assert problems == [
        "'IBUPROFEN': reviewed as 'losartan', but the rules now give 'ibuprofeno'"
    ]
    ingredients.write(folder, source_dir)
    _made, variants, _overrides = ingredients.read(folder)
    (kept,) = [row for row in variants if row.text == "IBUPROFEN"]
    assert (kept.ingredient, kept.reviewed) == ("losartan", "yes")


def test_a_reviewed_row_that_the_rules_agree_with_is_no_problem(
    check_with: Change,
) -> None:
    assert check_with(ingredients.VARIANTS, "IBUPROFENO", reviewed="yes") == []


def test_a_reviewed_row_without_an_ingredient_adds_none(
    folders: tuple[Path, Path], check_with: Change
) -> None:
    folder, source_dir = folders

    assert check_with(ingredients.VARIANTS, "RP287-953", reviewed="yes") == []
    ingredients.write(folder, source_dir)
    made, _variants, _overrides = ingredients.read(folder)
    assert "" not in {row.id for row in made}


def test_a_reviewed_row_alone_with_its_ingredient_keeps_the_name() -> None:
    texts = [CumIngredient("VIRUS CONTRA LA RABIA PRODUCIDO EN CELULAS", 1, 1, 0)]
    by_hand = [Override("text", texts[0].text, "virus-de-la-rabia", "", "")]
    names, variants = ingredients.generate(texts, by_hand)
    variants = [dataclasses.replace(row, reviewed="yes") for row in variants]

    again, _ = ingredients.generate(texts, by_hand, (names, variants))

    assert [row.name for row in again] == ["Virus de la rabia"]


def test_a_salt_among_words_about_the_product_is_kept() -> None:
    texts = [
        CumIngredient("IBUPROFENO SODICO DIHIDRATO COMPACTADO TIPO B", 1, 1, 0),
        CumIngredient("IBUPROFENO", 50, 40, 8),
    ]
    by_hand = [Override("text", texts[0].text, "ibuprofeno", "", "")]

    _, variants = ingredients.generate(texts, by_hand)

    assert [(row.ingredient, row.salt) for row in variants] == [
        ("ibuprofeno", ""),
        ("ibuprofeno", "SODICO"),
    ]


def test_a_reviewed_name_stays(folders: tuple[Path, Path], check_with: Change) -> None:
    folder, source_dir = folders

    assert (
        check_with(ingredients.INGREDIENTS, "ibuprofeno", name="IBU", reviewed="yes")
        == []
    )
    ingredients.write(folder, source_dir)
    made, _variants, _overrides = ingredients.read(folder)
    assert Ingredient("ibuprofeno", "IBU", "cum", "", "", "yes") in made


# Synonyms and names -------------------------------------------------------------


def test_a_synonym_keeps_its_row_and_says_what_it_is() -> None:
    made, variants = ingredients.generate(CUM, OVERRIDES, synonyms=SYNONYMS)

    by_id = {row.id: row for row in made}
    assert by_id["folacina"].same_as == "acido-folico"
    assert by_id["folacina"].name == "Folacina"
    # The text leads to the name it uses, and `current` to the ingredient.
    assert {row.text: row.ingredient for row in variants}["FOLACINA"] == "folacina"
    assert ingredients.current(made) == {"folacina": "acido-folico"}


@pytest.mark.parametrize(
    ("text", "synonym", "salt"),
    [
        ("DIFENILHIDANTOINATO", ("structure", "SODICO"), "SODICO"),
        # The salt the text gives stays; an ester goes before it.
        ("AMINOLEVULINATO CLORHIDRATO", ("structure", "SODICO"), "CLORHIDRATO"),
        ("AMINOLEVULINATO CLORHIDRATO", ("ester", "METILO"), "METILO CLORHIDRATO"),
    ],
)
def test_the_salt_in_the_name_of_a_synonym_is_not_lost(
    text: str, synonym: tuple[str, str], salt: str
) -> None:
    basis, part = synonym
    texts = [CumIngredient(text, 1, 1, 0), CumIngredient("FENITOINA", 5, 5, 0)]
    old = ingredients.slug(text.split()[0])
    rows = [Synonym(old, "fenitoina", basis, part, "La misma")]

    _made, variants = ingredients.generate(texts, synonyms=rows)

    assert {row.text: row.salt for row in variants} == {text: salt, "FENITOINA": ""}


def test_a_name_that_changes_needs_a_new_review() -> None:
    made, variants = ingredients.generate(CUM, OVERRIDES)
    reviewed = [dataclasses.replace(row, reviewed="yes") for row in made]
    names = [
        Name("ibuprofeno", "Ibuprofeno", "chembl", ""),
        Name("losartan", "Losartano", "chembl", "Otro nombre"),
    ]

    again, _ = ingredients.generate(CUM, OVERRIDES, (reviewed, variants), (), names)

    by_id = {row.id: row for row in again}
    assert by_id["ibuprofeno"] == Ingredient(
        "ibuprofeno", "Ibuprofeno", "chembl", "", "", "yes"
    )
    assert by_id["losartan"] == Ingredient(
        "losartan", "Losartano", "chembl", "", "Otro nombre", "no"
    )
    # Without its row in names.csv, the name is the CUM's again.
    last, _ = ingredients.generate(CUM, OVERRIDES, (again, variants))
    assert {row.id: row for row in last}["losartan"] == Ingredient(
        "losartan", "Losartán", "cum", "", "", "no"
    )


def test_two_rows_for_one_id_are_reported(folders: tuple[Path, Path]) -> None:
    folder, source_dir = folders
    write(folder / ingredients.SYNONYMS, Synonym, SYNONYMS * 2)
    write(folder / ingredients.NAMES, Name, NAMES * 2)

    problems = ingredients.check(folder, source_dir)

    assert "folacina: has more than one synonym row" in problems
    assert "losartan: has more than one name" in problems


def test_a_new_ingredient_waits_for_its_code(folders: tuple[Path, Path]) -> None:
    codes = {row.id: row for row in ingredients.read_codes(folders[0])}

    # "folacina" is a synonym, so it has no row.
    assert list(codes) == ["acido-folico", "ibuprofeno", "losartan"]
    assert codes["losartan"] == CODES[1]
    assert codes["ibuprofeno"].reason == "not_looked_up"


# The rules of the list ----------------------------------------------------------


def test_a_list_that_follows_every_rule_has_no_problems(
    folders: tuple[Path, Path],
) -> None:
    assert ingredients.check(*folders) == []


@pytest.mark.parametrize(
    ("file", "key", "changes", "problem"),
    [
        ("ingredients.csv", "losartan", {"id": "Losartan"}, "lowercase words"),
        ("ingredients.csv", "losartan", {"id": "ibuprofeno"}, "the id is repeated"),
        ("ingredients.csv", "losartan", {"name": "Ibuprofeno"}, "empty or repeated"),
        ("ingredients.csv", "losartan", {"name_source": "who"}, "unknown name_source"),
        ("ingredients.csv", "losartan", {"reviewed": "si"}, "yes or no"),
        ("ingredients.csv", "losartan", {"id": "x"}, "x: no text leads to"),
        ("ingredients.csv", "losartan", {"id": "x"}, "unknown ingredient 'losartan'"),
        ("ingredient_variants.csv", "IBUPROFENO", {"flag": "odd"}, "unknown flag"),
        ("ingredient_variants.csv", "IBUPROFENO", {"split": ""}, "unknown split"),
        ("ingredient_variants.csv", "IBUPROFENO", {"ingredient": ""}, "says why not"),
        ("ingredient_variants.csv", "IBUPROFENO", {"flag": "groups"}, "says why not"),
        ("ingredient_variants.csv", "IBUPROFENO", {"amount_of": "both"}, "do not fit"),
        ("ingredient_variants.csv", "IBUPROFENO", {"text": "X"}, "0 variants, not one"),
        ("ingredient_variants.csv", "IBUPROFENO", {"text": "X"}, "no longer has"),
        (
            "ingredient_variants.csv",
            "ACIDO FOLICO",
            {"ingredient": "losartan"},
            "lead to different places: acido-folico, losartan",
        ),
        (
            "ingredient_variants.csv",
            "IBUPROFENO",
            {"salt": "SODICO"},
            "not what the rules and the files by hand give",
        ),
        ("overrides.csv", "LOZARTAN", {"scope": "word"}, "unknown scope"),
        ("overrides.csv", "RP287-953", {"text": "RP1"}, "the CUM has no such text"),
        ("overrides.csv", "LOZARTAN", {"text": "IBUPROFEN"}, "more than one override"),
        ("overrides.csv", "LOZARTAN", {"flag": "odd"}, "unknown flag"),
        ("overrides.csv", "LOZARTAN", {"ingredient": ""}, "an ingredient or a flag"),
        ("overrides.csv", "LOZARTAN", {"ingredient": "x"}, "unknown ingredient 'x'"),
        ("ingredients.csv", "folacina", {"same_as": ""}, "0 rows of codes, not one"),
        ("names.csv", "losartan", {"name": "Losartano"}, "the files by hand give"),
        ("synonyms.csv", "folacina", {"id": "x"}, "x: unknown ingredient 'x'"),
        ("synonyms.csv", "folacina", {"same_as": "x"}, "unknown ingredient 'x'"),
        ("synonyms.csv", "folacina", {"same_as": "folacina"}, "another synonym"),
        ("synonyms.csv", "folacina", {"basis": "odd"}, "unknown basis"),
        ("synonyms.csv", "folacina", {"evidence": ""}, "gives no evidence"),
        ("names.csv", "losartan", {"id": "x"}, "unknown ingredient 'x'"),
        ("names.csv", "losartan", {"id": "folacina"}, "is a synonym"),
        ("names.csv", "losartan", {"source": "who"}, "unknown source"),
        (CODE_FILE, "losartan", {"id": "x"}, "'x': has a code but is not a current"),
        (CODE_FILE, "losartan", {"id": "x"}, "losartan: has 0 rows of codes"),
        (CODE_FILE, "losartan", {"id": "folacina"}, "is not a current ingredient"),
        (CODE_FILE, "losartan", {"unii": "JMS50MPO98"}, "is not a UNII"),
        (CODE_FILE, "losartan", {"unii": "JMS50MPO8"}, "is not a UNII"),
        (CODE_FILE, "losartan", {"parent_unii": "X"}, "'X' is not a UNII"),
        (CODE_FILE, "losartan", {"reason": "several"}, "and a reason for none"),
        (CODE_FILE, "losartan", {"basis": "odd"}, "unknown basis 'odd'"),
        (CODE_FILE, "losartan", {"evidence": "X"}, "does not fit the basis"),
        (CODE_FILE, "losartan", {"basis": "fda_name"}, "does not fit the basis"),
        (CODE_FILE, "losartan", {"reviewed": ""}, "the review of the code"),
        (CODE_FILE, "ibuprofeno", {"reason": ""}, "unknown reason ''"),
        (CODE_FILE, "ibuprofeno", {"basis": "structure"}, "that it does not have"),
    ],
)
def test_a_broken_rule_is_reported(
    check_with: Change, file: str, key: str, changes: dict[str, str], problem: str
) -> None:
    problems = check_with(file, key, **changes)

    assert any(problem in line for line in problems), problems


def test_read_refuses_a_file_with_other_columns(folders: tuple[Path, Path]) -> None:
    folder, _source_dir = folders
    (folder / ingredients.INGREDIENTS).write_text("id,nombre\n", encoding="utf-8")

    with pytest.raises(IngredientsError) as error:
        ingredients.read(folder)

    assert error.value.problems == (
        "ingredients.csv: the columns should be id, name, name_source, same_as, note, "
        "reviewed",
    )


# The list the package carries ---------------------------------------------------


@pytest.fixture(scope="module")
def package() -> tuple[list[Ingredient], list[Variant], list[Override]]:
    return ingredients.read()


def test_the_package_list_follows_every_rule_and_is_what_the_rules_give() -> None:
    assert ingredients.check() == []


def test_the_texts_that_led_to_another_substance(
    package: tuple[list[Ingredient], list[Variant], list[Override]],
) -> None:
    listed, variants, _overrides = package
    leads = {row.text: row.ingredient for row in variants}
    acid = "VITAMINA A ACIDA (TRETINOINA) (ACIDO RETINOICO)"
    acetate = "ACETATO DE ALUMINIO HIDRÓXIDO. EQUIVALENTE A ACETATO DE ALUMINIO"
    assert leads[acid] == "tretinoina"
    assert leads[acetate] == "acetato-basico-de-aluminio"
    assert ingredients.current(listed)["alcohol-antiseptico"] == "etanol"


def test_every_text_of_the_cum_has_one_row(
    package: tuple[list[Ingredient], list[Variant], list[Override]],
) -> None:
    _made, variants, _overrides = package
    cum: list[CumIngredient] = sources.read_list(
        sources.DEFAULT_DEST, "cum_ingredients.csv"
    )

    assert sorted(row.text for row in variants) == sorted(row.text for row in cum)


def test_texts_that_differ_only_in_accents_spaces_or_signs_agree(
    package: tuple[list[Ingredient], list[Variant], list[Override]],
) -> None:
    _made, variants, _overrides = package
    leads: dict[str, str] = {}

    for row in variants:
        target = row.ingredient or row.flag
        assert leads.setdefault(squash(row.text), target) == target, row.text


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("acetaminofen", "paracetamol"),
        ("dipirona", "metamizol"),
        # An ester stays with its base.
        ("tenofovir-disoproxilo", "tenofovir"),
        # Found because they shared a UNII.
        ("alcohol", "etanol"),
        ("agua-destilada", "agua"),
        ("cloruro-cromico", "cloruro-de-cromo"),
        ("factor-antihemofilico-recombinante", "factor-viii-recombinante"),
        ("factor-humano-vonwillebrand-roc", "factor-von-willebrand"),
        ("indapamina", "indapamida"),
        ("thiamine", "tiamina"),
    ],
)
def test_names_of_one_substance_are_joined(
    package: tuple[list[Ingredient], list[Variant], list[Override]], old: str, new: str
) -> None:
    assert ingredients.current(package[0])[old] == new


@pytest.mark.parametrize(
    "group",
    [
        # An isomer is another substance than the mixture it comes from.
        ("bromfeniramina", "dexbromfeniramina"),
        ("cetirizina", "levocetirizina"),
        ("salbutamol", "levosalbutamol"),
        ("zopiclona", "eszopiclona"),
        ("pantenol", "dexpantenol"),
        # Names that look alike.
        ("cianocobalamina", "hidroxocobalamina", "vitamina-b12"),
        ("fluocinolona", "fluocinonida"),
        ("podofilina", "podofilotoxina"),
        ("prednisolona", "prednisona"),
        ("pseudoefedrina", "efedrina"),
        ("rifampicina", "rifamicina"),
        ("mebrofenina", "etifenina", "acido-n-imino-diacetico"),
        # An isotope and a prodrug.
        ("molibdato-de-sodio", "molibdato-de-sodio-mo-99"),
        ("aciclovir", "valaciclovir"),
        # A vitamin named by its letter can be more than one substance.
        ("vitamina-a", "retinol", "tretinoina"),
        ("vitamina-b6", "piridoxina"),
        ("vitamina-d", "colecalciferol", "ergocalciferol"),
        ("vitamina-e", "alfa-tocoferol"),
        ("vitamina-k", "fitomenadiona"),
        ("vitamina-b3", "acido-nicotinico", "nicotinamida"),
        # One UNII for all the epoetins, and one for the two enzyme mixtures.
        (
            "epoetina-beta",
            "eritropoyetina",
            "eritropoyetina-alfa-humana-recombinante",
        ),
        ("pancreatina", "pancrelipasa"),
        # The CUM writes "ACETATO DE ALUMINIO HIDRÓXIDO", which is the first one.
        ("acetato-basico-de-aluminio", "acetato-de-aluminio", "hidroxido-de-aluminio"),
        # Nothing read says that they are the same.
        ("dimeticona", "simeticona", "dimetilpolisiloxano"),
    ],
)
def test_different_substances_stay_apart(
    package: tuple[list[Ingredient], list[Variant], list[Override]],
    group: tuple[str, ...],
) -> None:
    now = ingredients.current(package[0])
    known = {row.id for row in package[0]}

    assert set(group) <= known
    assert len({now.get(each, each) for each in group}) == len(group)


# The command --------------------------------------------------------------------


def test_cli_ingredients_writes_the_lists(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(tmp_path / ingredients.OVERRIDES, Override, [])
    write(tmp_path / ingredients.SYNONYMS, Synonym, [])
    write(tmp_path / ingredients.NAMES, Name, [])

    code = main(["ingredients", "--dest", str(tmp_path)])

    assert code == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == f"Wrote the ingredients to {tmp_path}:"
    assert lines[2].split() == ["ingredient_variants.csv", "21047", "rows"]


def test_cli_ingredients_needs_the_overrides(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["ingredients", "--dest", str(tmp_path)])

    assert code == 1
    assert "could not be written" in capsys.readouterr().out


# The codes the package carries --------------------------------------------------

CAS_NUMBER = re.compile(r"\b(\d{2,7})-(\d{2})-(\d)\b")


@pytest.fixture(scope="module")
def codes() -> dict[str, Code]:
    return {row.id: row for row in ingredients.read_codes()}


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("omeprazol", "esomeprazol"),
        ("salbutamol", "levosalbutamol"),
        ("aciclovir", "valaciclovir"),
        ("doxorubicina", "epirubicina"),
        ("medroxiprogesterona", "didrogesterona"),
        ("fenofibrato", "acido-fenofibrico"),
    ],
)
def test_different_substances_have_different_codes(
    codes: dict[str, Code], one: str, other: str
) -> None:
    assert codes[one].unii != codes[other].unii


@pytest.mark.parametrize(
    ("ingredient", "unii"),
    [
        # The base, not the salt or the hydrate that the source also has.
        ("clindamicina", "3U02EL437C"),
        ("metamizol", "934T64RMNJ"),
        ("tenofovir", "W4HFE001U5"),
        # The source calls other substances by these names.
        ("policarbofilo", "W25LM17A4W"),
        ("didrogesterona", "90I02KLE8K"),
        ("diosmectita", ""),
        # The acid, not the sodium salt that the source also has.
        ("mifamurtida", "EQD2NNX741"),
        # Its texts say nicotinamide, and the name can also be nicotinic acid.
        ("vitamina-b3", ""),
        # The CUM does not say enough, and a person chose.
        ("alcanfor", "5TJD82A1ET"),
        ("carbonato-de-magnesio", "0E53J927NA"),
        ("lactosa", "J2B2A4N98G"),
        ("vitamina-e", "H4N855PNZ1"),
    ],
)
def test_the_code_is_of_the_ingredient(
    codes: dict[str, Code], ingredient: str, unii: str
) -> None:
    assert codes[ingredient].unii == unii


def test_simethicone_has_the_code_of_its_active_component(
    codes: dict[str, Code],
) -> None:
    """The one exception: no code of simethicone itself was found.

    The FDA's page of this code lists "SIMETHICONE COMPONENT DIMETHICONE".
    """
    assert codes["simeticona"].unii == codes["dimeticona"].unii == "92RU3N3Y1O"


def test_only_known_ingredients_share_a_code(codes: dict[str, Code]) -> None:
    """Two names with one code are synonyms to join, a wrong code or one of these.

    The data card says why each group stays apart.
    """
    rows: dict[str, set[str]] = {}
    for row in codes.values():
        if row.unii:
            rows.setdefault(row.unii, set()).add(row.id)

    assert {unii: ids for unii, ids in rows.items() if len(ids) > 1} == {
        "64FS3BFH5W": {
            "epoetina-beta",
            "eritropoyetina",
            "eritropoyetina-alfa-humana-recombinante",
        },
        "92RU3N3Y1O": {"dimeticona", "dimetilpolisiloxano", "simeticona"},
        "FQ3DRG0N5K": {"pancreatina", "pancrelipasa"},
        "H4N855PNZ1": {"alfa-tocoferol", "vitamina-e"},
    }


def test_the_package_has_no_cas_numbers() -> None:
    """CAS numbers need a license to be published, so none may slip in."""

    def is_one(first: str, second: str, last: str) -> bool:
        digits = [int(each) for each in reversed(first + second)]
        return sum(n * d for n, d in enumerate(digits, 1)) % 10 == int(last)

    assert is_one("7732", "18", "5")  # water: the test can tell one
    folder = Path(ingredients.__file__).parent
    for path in [*folder.rglob("*.csv"), *folder.rglob("*.json")]:
        found = CAS_NUMBER.findall(path.read_text(encoding="utf-8"))
        assert not [each for each in found if is_one(*each)], path.name

"""Tests of the measure, with labels made up here."""

from collections.abc import Callable
from pathlib import Path

import pytest

from colombia_medicines_normalizer import evaluation, labelling, normalizer
from colombia_medicines_normalizer.evaluation import Part, Tally
from colombia_medicines_normalizer.normalizer import (
    Component,
    Lists,
    Normalized,
    Normalizer,
)

from .conftest import ROOT

NAMES = {
    "N1": "ACETAMINOFEN 500 MG TABLETAS",
    "N2": "MARCA 5 MG/20 MG",
    "N3": "LORATADINA 1 MG/ML + CAFEINA 0.5 G JARABE",
}
RAW = {"C1": "BESILATO DE AMLODIPINO 6.94 MG EQUIVALENTE A 5 MG DE AMLODIPINO"}


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """Three names and a raw material, with their labels."""
    lines = {
        labelling.DESCRIPTIONS: [
            "id,group,text,registration,known",
            *(f"{id},product,{text},1,no" for id, text in NAMES.items()),
            *(f"{id},composition,{text},2,no" for id, text in RAW.items()),
        ],
        labelling.LABELS: [
            "id,form,other_form,registered,doubt,note",
            "N1,tableta,,ACETAMINOFEN,no,",
            "N2,,,AMLODIPINO; VALSARTAN,yes,two readings",
            "N3,,jarabe raro,LORATADINA,no,",
            "C1,,,,no,",
        ],
        labelling.COMPONENTS: [
            "id,position,name,amount,unit,per_amount,per_unit,"
            "reference_amount,reference_unit",
            "N1,1,paracetamol,500,mg,,,,",
            "N2,1,,5,mg,,,,",
            "N2,2,,20,mg,,,,",
            "N3,1,loratadina,1,mg,1,mL,,",
            "N3,2,cafeína,0.5,g,,,,",
            "C1,1,amlodipino,6.94,mg,,,5,mg",
        ],
    }
    for name, rows in lines.items():
        (tmp_path / name).write_text("\n".join(rows) + "\n", encoding="utf-8")
    return tmp_path


def always(**answers: Normalized) -> Callable[[str], Normalized]:
    """A method that gives an answer for some ids and nothing for the others."""
    texts = NAMES | RAW
    by_text = {texts[id]: answer for id, answer in answers.items()}
    return lambda text: by_text.get(text, answer(text))


def answer(text: str = "", *parts: Component, form: str = "") -> Normalized:
    return Normalized(text, parts, form, "", "", "")


def part(
    ingredient: str = "", amount: str = "", unit: str = "mg", **more: str
) -> Component:
    found = more.pop("found", "written" if ingredient else "")
    return Component(
        ingredient=ingredient,
        found=found,
        amount=amount,
        unit=unit if amount else "",
        **more,
    )


def counts(
    folder: Path, **answers: Normalized
) -> dict[tuple[str, str], tuple[int, ...]]:
    tallies = evaluation.measure(always(**answers), evaluation.cases(folder))
    return {(row.id, row.field): (row.given, row.label, row.right) for row in tallies}


def test_a_right_answer_has_everything_right(folder: Path) -> None:
    found = counts(folder, N1=answer("", part("paracetamol", "500.0"), form="tableta"))
    assert found["N1", "substances"] == (1, 1, 1)
    assert found["N1", "strengths"] == (1, 1, 1)
    assert found["N1", "form"] == (1, 1, 1)


def test_the_label_can_use_another_name_of_the_list(folder: Path) -> None:
    # The label says "paracetamol" and the text ACETAMINOFEN: they are one id.
    same = evaluation.Same()
    assert same.key("Paracetamol") == same.key("paracetamol") == "paracetamol"
    assert same.key("algo que no está") == same.key("no está algo que")


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("norfloxacina", "norfloxacino"),
        ("fosfato de calcio dibásico", "fosfato-dibasico-de-calcio"),
        # Not in the list, on either side.
        ("extracto de planta rara", "planta raro extracto"),
    ],
)
def test_two_spellings_are_the_same_substance(one: str, other: str) -> None:
    same = evaluation.Same()
    assert same.key(one) == same.key(other)


def test_two_substances_are_not_the_same_for_a_vowel() -> None:
    same = evaluation.Same()
    assert same.key("salbutamol") != same.key("levosalbutamol")
    # A spelling that leads to two ingredients leads to none of them.
    same._loose[evaluation._loose("cosa rara")] = {"uno", "dos"}
    assert same.key("cosa raro") not in ("uno", "dos")


def test_the_words_of_a_label_that_name_a_form_are_that_form(folder: Path) -> None:
    path = folder / labelling.LABELS
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("jarabe raro", "gotas oticas"), encoding="utf-8")
    assert counts(folder, N3=answer("", form="gotas-oticas"))["N3", "form"] == (1, 1, 1)


def test_an_ingredient_of_the_brand_is_not_written(folder: Path) -> None:
    brand = part("amlodipino", "5", found="brand")
    found = counts(folder, N2=answer("", brand, part("", "20")))
    assert found["N2", "substances"] == (0, 0, 0)
    assert found["N2", "strengths"] == (2, 2, 2)


def test_with_two_substances_a_strength_goes_with_its_own(folder: Path) -> None:
    crossed = answer(
        "",
        part("loratadina", "0.5", "g"),
        part("cafeina", "1", per_amount="1", per_unit="mL"),
    )
    found = counts(folder, N3=crossed)
    assert found["N3", "substances"] == (2, 2, 2)
    assert found["N3", "strengths"] == (2, 2, 0)


def test_a_unit_is_not_converted_and_what_it_comes_in_counts(folder: Path) -> None:
    given = answer("", part("loratadina", "1"), part("cafeina", "500"))
    assert counts(folder, N3=given)["N3", "strengths"] == (2, 2, 0)


def test_a_form_that_is_not_in_the_list_is_missed(folder: Path) -> None:
    assert counts(folder)["N3", "form"] == (0, 1, 0)
    assert counts(folder, N3=answer("", form="jarabe"))["N3", "form"] == (1, 1, 0)


def test_an_amount_on_the_other_side_is_wrong(folder: Path) -> None:
    right = part("amlodipino", "6.94", reference_amount="5", reference_unit="mg")
    other = part("amlodipino", "5", reference_amount="6.94", reference_unit="mg")
    assert counts(folder, C1=answer("", right))["C1", "strengths"] == (2, 2, 2)
    assert counts(folder, C1=answer("", other))["C1", "strengths"] == (2, 2, 0)


def test_whole_and_empty(folder: Path) -> None:
    method = always(N1=answer("", part("paracetamol", "500"), form="tableta"))
    tallies = evaluation.measure(method, evaluation.cases(folder))
    assert evaluation.whole(tallies, "product") == Part(1, 3)
    assert evaluation.empty(tallies, "product", "substances") == (
        Part(2, 3),
        Part(1, 3),
    )


def test_wilson_gives_the_known_interval() -> None:
    # 45 of 50, from the formula by hand: 0.786 to 0.957.
    low, high = Part(45, 50).interval
    assert (round(low, 3), round(high, 3)) == (0.786, 0.957)
    assert Part(0, 0).interval == (0.0, 1.0)
    assert str(Part(1, 1)).startswith("1.00 (")


def test_the_f1_joins_precision_and_recall() -> None:
    rows = [
        Tally(str(n), "product", "form", 1, 1, int(n < 6), "", "") for n in range(8)
    ] + [Tally("9", "product", "form", 0, 2, 0, "", "")]
    one = evaluation.score(rows, "product", "form")
    assert (one.precision, one.recall) == (Part(6, 8), Part(6, 10))
    assert one.f1 == pytest.approx(12 / 18)
    assert one.f1_interval[0] < one.f1 < one.f1_interval[1]
    assert one.f1_interval == evaluation.score(rows, "product", "form").f1_interval
    assert evaluation.score([], "product", "form").f1 == 0


@pytest.mark.parametrize(
    ("mine", "theirs", "kind"),
    [
        (part("a", "500"), part("a", "500.0"), "same"),
        (part("a", "0.5", "g"), part("a", "500"), "other unit or volume"),
        (
            part("a", "250", per_amount="5", per_unit="mL"),
            part("a", "5", "g", per_amount="100", per_unit="mL"),
            "other unit or volume",
        ),
        (part("a", "2", "%"), part("a", "20", "mg/mL"), "other unit or volume"),
        (part("a", "10"), part("a", "13.8"), "different"),
        (part("a", "10"), part("a", "no"), "different"),
    ],
)
def test_the_amount_of_the_cum(mine: Component, theirs: Component, kind: str) -> None:
    assert evaluation._worst([mine], [theirs]) == kind


def test_through_the_brand_counts_all_the_ingredients(folder: Path) -> None:
    method = always(
        N2=answer(
            "", part("amlodipino", found="brand"), part("valsartan", found="brand")
        ),
        N3=answer("", part("loratadina"), part("cafeina")),
    )
    found = evaluation.through_the_brand(method, evaluation.cases(folder))
    assert found.names == 3
    assert (found.ingredients.given, found.ingredients.label) == (4, 4)
    assert found.ingredients.right == 3
    assert found.written == Part(1, 2)
    assert found.exact == Part(1, 3)
    assert found.no_ingredient == Part(1, 3)


def test_the_report_says_every_part(folder: Path, tmp_path: Path) -> None:
    details = tmp_path / "details.csv"
    text = evaluation.report(details=details, folder=folder)
    assert "names of products (3)" in text
    assert "without the 1 doubtful labels" in text
    assert "simple rules" in text
    assert "The goals for the names of products" in text
    rows = details.read_text(encoding="utf-8").splitlines()
    assert rows[0] == "id,group,field,given,label,right,wrong_items,missed_items"
    assert len(rows) == 1 + 3 * 3 + 2


def test_a_method_is_what_normalize_is() -> None:
    method: evaluation.Method = normalizer.normalize
    assert method("ACETAMINOFEN 500 MG").components[0].ingredient == "paracetamol"


def test_a_goal_is_reached_or_not() -> None:
    assert evaluation._goal("form", 0.95, Part(95, 100)).endswith("  reached")
    assert evaluation._goal("form", 0.95, Part(94, 100)).endswith("  not reached")
    # 0.949 is shown as 0.95, and it is not 0.95.
    assert evaluation._goal("form", 0.95, Part(949, 1000)).endswith("  not reached")


# The published numbers -------------------------------------------------------------


def test_the_page_shows_what_the_code_gives() -> None:
    page = (ROOT / "docs" / "evaluation.md").read_text(encoding="utf-8")
    assert f"```text\n{evaluation.report()}\n```" in page


def test_the_readme_shows_what_the_code_gives() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    method = Normalizer(Lists.load(held_out=False)).normalize
    tallies = evaluation.measure(method, evaluation.cases())
    rows = [
        ("Substance, when the name says it", "product", "substances"),
        ("Strength with its unit", "product", "strengths"),
        ("Dosage form", "product", "form"),
        ("Substance", "composition", "substances"),
        ("Strength with its unit", "composition", "strengths"),
    ]
    for title, group, field in rows:
        one = evaluation.score(tallies, group, field)
        assert f"\n| {title} | {one.precision} | {one.recall} |\n" in readme
    names = evaluation.whole(tallies, "product").value
    raw = evaluation.whole(tallies, "composition").value
    said = f"in {names:.0%} of the names, and the two of a raw material in {raw:.0%}."
    assert said in " ".join(readme.split())

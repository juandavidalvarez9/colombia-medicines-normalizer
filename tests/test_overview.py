"""The numbers of the test page: they are the ones of the files and of the documents."""

import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from colombia_medicines_normalizer import (
    demo,
    evaluation,
    forms,
    ingredients,
    labelling,
    sources,
)
from colombia_medicines_normalizer.normalizer import normalize
from colombia_medicines_normalizer.overview import EXAMPLES, TOP, overview

from .conftest import ROOT

SCRIPT = (Path(demo.__file__).parent / "site" / "overview.js").read_text(
    encoding="utf-8"
)
README = (ROOT / "README.md").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def data() -> dict[str, Any]:
    return overview()


def _complete(data: dict[str, Any], name: str) -> dict[str, Any]:
    (found,) = [each for each in data["complete"] if each["list"] == name]
    return dict(found)


def test_the_cards_count_the_lists(data: dict[str, Any]) -> None:
    listed, variants, _ = ingredients.read()
    lists = data["lists"]

    assert lists["ingredients"] == len({row.same_as or row.id for row in listed})
    assert lists["texts"] == len(variants)
    assert lists["forms"] == len(forms.read()[0])
    for count in ("ingredients", "brands", "forms"):
        assert f"{lists[count]:,}" in README


def _published() -> str:
    """The page up to the first set, which the version before measured."""
    page = (ROOT / "docs" / "evaluation.md").read_text(encoding="utf-8")
    return page.split("\n## The first 300\n", 1)[0]


def test_the_measure_is_the_published_one(data: dict[str, Any]) -> None:
    published = _published()
    number = r"([\d.]+) \(([\d.]+) to ([\d.]+)\)\s+"
    rows = re.findall(
        rf"^  (\w+)\s+(\d+)\s+(\d+)\s+(\d+)  {number}{number}([\d.]+)",
        published,
        re.MULTILINE,
    )
    said = []
    for each in data["accuracy"]:
        right, all_found = each["precision"], each["recall"]
        said.append(
            (
                each["field"],
                str(right["total"]),
                str(all_found["total"]),
                str(right["count"]),
                *(
                    f"{part[key]:.2f}"
                    for part in (right, all_found)
                    for key in ("value", "low", "high")
                ),
                f"{each['f1']:.2f}",
            )
        )
    assert said == rows

    (simple,) = re.findall(r"^simple rules +(.+)$", published, re.MULTILINE)
    numbers = simple.split()
    del numbers[3]  # The whole description, which the page does not show.
    assert [f"{each['simple_f1']:.2f}" for each in data["accuracy"]] == numbers[:5]


def test_every_name_was_found_in_one_way(data: dict[str, Any]) -> None:
    found, names = data["found"], data["described"]["product"]
    assert found["written"] + found["brand"] + found["none"] == names
    published = _published()
    assert f"{found['none'] / names:.0%} of the names get no ingredient" in published
    assert f"right {found['right']['value']:.0%} of the time" in published


def test_the_rankings_are_in_order(data: dict[str, Any]) -> None:
    for what, ranking in data["rankings"].items():
        counts = [each["count"] for each in ranking]
        assert len(ranking) == TOP
        assert counts == sorted(counts, reverse=True)
        for each in ranking:
            assert data["ingredients"][each["id"]][what] == each["count"]


def test_a_ranking_has_the_ingredient_with_its_synonyms(data: dict[str, Any]) -> None:
    listed, variants, _ = ingredients.read()
    current = {row.id: row.same_as or row.id for row in listed}
    texts = Counter(current[row.ingredient] for row in variants if row.ingredient)
    for each in data["rankings"]["texts"]:
        assert each["count"] == texts[each["id"]]
    assert {each["count"] for each in data["rankings"]["texts"]} == {
        count for _, count in texts.most_common(TOP)
    }


def test_the_examples_read_as_their_ingredient(data: dict[str, Any]) -> None:
    labelled = {
        row.text
        for folder, _ in labelling.SETS.values()
        for row in labelling.read(labelling.DESCRIPTIONS, folder)
    }
    for id, each in data["ingredients"].items():
        texts, names = each["examples"]["texts"], each["examples"]["brands"]
        assert len(texts) == EXAMPLES
        assert labelled.isdisjoint([*texts, *names])
        for text in (*texts, *names):
            assert id in {part.ingredient for part in normalize(text).components}, text


def test_every_registration_has_a_form_or_is_said_to_have_none(
    data: dict[str, Any],
) -> None:
    written = sources.read_list(sources.DEFAULT_DEST, "cum_dosage_forms.csv")
    counted = sum(each["count"] for each in data["forms"])
    without = data["forms_without"]
    assert counted + without["several"] == sum(row.registrations for row in written)
    assert sum(each["texts"] for each in data["forms"]) < len(written)


def test_what_is_missing_adds_up_and_is_explained(data: dict[str, Any]) -> None:
    for each in data["complete"]:
        missing = sum(reason["count"] for reason in each["reasons"])
        assert each["count"] + missing == each["total"]
        assert f"  {each['list']}: {{" in SCRIPT
        for reason in each["reasons"]:
            assert f"{reason['reason']}: " in SCRIPT


def test_the_documents_say_how_much_of_the_cum_has_a_code(data: dict[str, Any]) -> None:
    card = (ROOT / "docs" / "data-card.md").read_text(encoding="utf-8")
    unii, atc = _complete(data, "unii"), _complete(data, "atc")
    assert f"cover {unii['rows']:.1%} of the rows of the composition" in README
    assert f"cover {unii['rows']:.1%} of the composition rows" in card
    assert f"cover {atc['rows']:.1%} of the rows of the composition" in card


def test_the_page_has_words_for_every_field() -> None:
    for group, fields in evaluation.FIELDS.items():
        assert f"{group}: " in SCRIPT
        for field in fields:
            assert f"{field}: " in SCRIPT
